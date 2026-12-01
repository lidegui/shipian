#![cfg_attr(not(debug_assertions), windows_subsystem = "windows")]
use serde::Deserialize;
use std::{
    io::{BufRead, BufReader, Write},
    path::PathBuf,
    process::{ChildStdin, Command, Stdio},
    sync::{Arc, Mutex},
};
use tauri::{Emitter, Manager, State};

struct Job {
    id: String,
    pid: u32,
    input: ChildStdin,
    cancelled: bool,
}
#[derive(Clone, Default)]
struct Jobs(Arc<Mutex<Option<Job>>>);
#[derive(Deserialize)]
#[serde(rename_all = "camelCase")]
struct Request {
    op: String,
    url: String,
    quality: Option<String>,
    subtitle: Option<String>,
    directory: Option<String>,
}

fn command(app: &tauri::AppHandle) -> Result<Command, String> {
    let resource = app.path().resource_dir().map_err(|e| e.to_string())?;
    let executable = resource.join("engine").join(if cfg!(windows) {
        "video-engine.exe"
    } else {
        "video-engine"
    });
    if executable.is_file() {
        return Ok(Command::new(executable));
    }
    #[cfg(debug_assertions)]
    {
        let base = PathBuf::from(env!("CARGO_MANIFEST_DIR")).join("../engine");
        let py = base.join(if cfg!(windows) {
            ".venv/Scripts/python.exe"
        } else {
            ".venv/bin/python"
        });
        if py.is_file() {
            let mut c = Command::new(py);
            c.arg(base.join("worker.py"));
            return Ok(c);
        }
    }
    Err("下载组件未准备好，请按使用说明构建下载组件。".into())
}
fn stop(pid: u32) {
    #[cfg(unix)]
    {
        let _ = Command::new("kill")
            .args(["-TERM", "--", &format!("-{}", pid)])
            .status();
    }
    #[cfg(windows)]
    {
        let _ = Command::new("taskkill")
            .args(["/PID", &pid.to_string(), "/T", "/F"])
            .creation_flags(0x08000000)
            .status();
    }
}
#[cfg(windows)]
use std::os::windows::process::CommandExt;

#[tauri::command]
fn start_job(
    app: tauri::AppHandle,
    jobs: State<Jobs>,
    id: String,
    request: Request,
) -> Result<(), String> {
    if !["inspect", "download"].contains(&request.op.as_str()) {
        return Err("未知操作".into());
    }
    if id.len() > 100 || request.url.len() > 10000 {
        return Err("输入内容过长".into());
    }
    let mut slot = jobs.0.lock().map_err(|_| "任务状态不可用")?;
    if slot.is_some() {
        return Err("请等待当前任务完成或取消。".into());
    }
    let mut cmd = command(&app)?;
    cmd.stdin(Stdio::piped())
        .stdout(Stdio::piped())
        .stderr(Stdio::null());
    #[cfg(unix)]
    {
        use std::os::unix::process::CommandExt;
        cmd.process_group(0);
    }
    #[cfg(windows)]
    cmd.creation_flags(0x08000000);
    let mut child = cmd
        .spawn()
        .map_err(|e| format!("无法启动下载组件：{}", e))?;
    let mut input = child.stdin.take().ok_or("无法连接下载组件")?;
    let payload = serde_json::json!({"op":request.op,"url":request.url,"quality":request.quality,"subtitle":request.subtitle,"directory":request.directory});
    if writeln!(input, "{}", payload).is_err() {
        let _ = child.kill();
        return Err("下载组件连接失败".into());
    }
    let output = child.stdout.take().ok_or("无法读取下载状态")?;
    *slot = Some(Job {
        id: id.clone(),
        pid: child.id(),
        input,
        cancelled: false,
    });
    let state = jobs.inner().clone();
    std::thread::spawn(move || {
        let mut terminal = false;
        for line in BufReader::new(output).lines().map_while(Result::ok) {
            if let Ok(mut value) = serde_json::from_str::<serde_json::Value>(&line) {
                if !value.is_object() {
                    continue;
                }
                let kind = value["type"].as_str().unwrap_or("");
                terminal |= ["result", "error", "cancelled"].contains(&kind);
                value["jobId"] = id.clone().into();
                let _ = app.emit("download-event", value);
            }
        }
        let _ = child.wait();
        // Clear before emitting idle, allowing the next request without a race.
        let mut cancelled = false;
        if let Ok(mut slot) = state.0.lock() {
            if slot.as_ref().is_some_and(|j| j.id == id) {
                cancelled = slot.as_ref().is_some_and(|j| j.cancelled);
                *slot = None;
            }
        }
        if !terminal {
            let _=app.emit("download-event",if cancelled {serde_json::json!({"jobId":id,"type":"cancelled"})} else {serde_json::json!({"jobId":id,"type":"error","message":"下载组件意外退出，请重试。"})});
        }
        let _ = app.emit(
            "download-event",
            serde_json::json!({"jobId":id,"type":"idle"}),
        );
    });
    Ok(())
}
#[tauri::command]
fn cancel_job(jobs: State<Jobs>, id: String) -> Result<(), String> {
    let mut slot = jobs.0.lock().map_err(|_| "任务状态不可用")?;
    if let Some(job) = slot.as_mut() {
        if job.id == id {
            writeln!(job.input, "{{\"cancel\":true}}").map_err(|_| "任务已结束".to_string())?;
            job.cancelled = true;
            let state = jobs.inner().clone();
            std::thread::spawn(move || {
                // Network/browser/FFmpeg waits are otherwise bounded. Escalate
                // only when graceful cancellation cannot finish in 20 seconds.
                std::thread::sleep(std::time::Duration::from_secs(20));
                if let Ok(slot) = state.0.lock() {
                    if let Some(job) = slot.as_ref() {
                        if job.id == id && job.cancelled {
                            stop(job.pid);
                        }
                    }
                }
            });
        }
    }
    Ok(())
}
#[tauri::command]
fn default_directory(app: tauri::AppHandle) -> Result<String, String> {
    app.path()
        .download_dir()
        .map(|p| p.to_string_lossy().into_owned())
        .map_err(|e| e.to_string())
}
#[tauri::command]
fn show_file(path: String) -> Result<(), String> {
    let path = PathBuf::from(path);
    if !path.exists() || !path.is_absolute() {
        return Err("文件或目录不存在".into());
    }
    #[cfg(target_os = "macos")]
    let mut cmd = {
        let mut c = Command::new("open");
        if path.is_file() {
            c.arg("-R");
        }
        c.arg(&path);
        c
    };
    #[cfg(windows)]
    let mut cmd = {
        let mut c = Command::new("explorer.exe");
        if path.is_file() {
            c.arg(format!("/select,{}", path.display()));
        } else {
            c.arg(&path);
        }
        c
    };
    #[cfg(not(any(target_os = "macos", windows)))]
    let mut cmd = {
        let mut c = Command::new("xdg-open");
        c.arg(if path.is_file() {
            path.parent().unwrap_or(&path)
        } else {
            &path
        });
        c
    };
    cmd.spawn().map_err(|e| e.to_string())?;
    Ok(())
}
fn main() {
    let jobs = Jobs::default();
    let shutdown = jobs.clone();
    let app = tauri::Builder::default()
        .manage(jobs)
        .plugin(tauri_plugin_dialog::init())
        .invoke_handler(tauri::generate_handler![
            start_job,
            cancel_job,
            default_directory,
            show_file
        ])
        .build(tauri::generate_context!())
        .expect("应用启动失败");
    app.run(move |_, event| {
        if let tauri::RunEvent::Exit = event {
            if let Ok(mut slot) = shutdown.0.lock() {
                if let Some(job) = slot.take() {
                    stop(job.pid);
                }
            }
        }
    });
}
