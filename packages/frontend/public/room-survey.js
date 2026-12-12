"use strict";

const byId = id => document.getElementById(id);
const value = number => Number.isFinite(number) ? number : null;
const degrees = number => number === null ? "—" : Math.round(number) + "°";
const clock = ms => {
  const seconds = Math.floor(ms / 1000);
  return [Math.floor(seconds / 60), seconds % 60].map(n => String(n).padStart(2, "0")).join(":");
};
let stream, recorder, session, origin, timer, latest;
let stage = "idle";
let permission = "unknown";
let generation = 0;
const urls = [];

function showStage(next) {
  stage = next;
  byId("prepare").hidden = !["idle", "preparing"].includes(next);
  byId("prepare").disabled = next === "preparing";
  byId("record").hidden = next !== "ready";
  byId("cancel").hidden = next !== "ready";
  byId("stop").hidden = next !== "recording";
  byId("markers").hidden = next !== "recording";
  byId("result").hidden = next !== "finished";
  byId("room").disabled = byId("reference").disabled = !["idle", "ready"].includes(next);
  byId("mode").textContent = {idle:"待機中", preparing:"準備中", ready:"撮影準備", recording:"● 録画中", stopping:"保存準備中", finished:"撮影終了"}[next];
}

function orientation() {
  return value(screen.orientation?.angle) ?? value(window.orientation);
}

function renderSensor(sample) {
  byId("heading").textContent = degrees(sample?.magneticHeadingDeg ?? null);
  byId("pitch").textContent = degrees(sample?.betaDeg ?? null);
  byId("roll").textContent = degrees(sample?.gammaDeg ?? null);
}

function readSensor(event) {
  if (!["ready", "preparing", "recording"].includes(stage)) return;
  const heading = value(event.webkitCompassHeading);
  const accuracy = value(event.webkitCompassAccuracy);
  const sample = {
    alphaDeg: value(event.alpha), betaDeg: value(event.beta), gammaDeg: value(event.gamma),
    absolute: event.absolute === true,
    magneticHeadingDeg: heading !== null && heading >= 0 && heading < 360 && (accuracy === null || accuracy >= 0) ? heading : null,
    compassAccuracyDeg: accuracy !== null && accuracy >= 0 ? accuracy : null,
    screenAngleDeg: orientation()
  };
  const now = performance.now();
  latest = {now, sample};
  renderSensor(sample);
  if (stage === "recording") session.samples.push({tMs: Math.round(now - origin), ...sample});
}
window.addEventListener("deviceorientation", readSensor);

function release() {
  generation++;
  clearInterval(timer);
  stream?.getTracks().forEach(track => track.stop());
  stream = null;
  byId("preview").srcObject = null;
  byId("preview").hidden = true;
  byId("standby").hidden = false;
  latest = null;
  renderSensor(null);
}

async function prepare() {
  showStage("preparing");
  const attempt = ++generation;
  try {
    if (!window.isSecureContext || !navigator.mediaDevices?.getUserMedia || !window.MediaRecorder) {
      throw new Error("HTTPSでこのページを開き、カメラ録画に対応したSafariを使用してください。");
    }
    const sensor = window.DeviceOrientationEvent;
    permission = sensor ? "implicit" : "unavailable";
    if (sensor?.requestPermission) {
      try { permission = await sensor.requestPermission(true); }
      catch { permission = "denied"; }
    }
    if (attempt !== generation) return;
    const camera = await navigator.mediaDevices.getUserMedia({
      audio: false, video: {facingMode: {ideal: "environment"}, width: {ideal: 1280}, height: {ideal: 720}}
    });
    if (attempt !== generation) { camera.getTracks().forEach(track => track.stop()); return; }
    stream = camera;
    const track = stream.getVideoTracks()[0];
    track.onended = () => interrupt("camera-ended", "カメラとの接続が終了しました。");
    track.onmute = () => interrupt("camera-muted", "カメラ映像が中断されました。");
    const video = byId("preview");
    video.srcObject = camera;
    await video.play();
    if (attempt !== generation) return;
    video.hidden = false;
    byId("standby").hidden = true;
    showStage("ready");
    byId("status").textContent = ["unavailable", "denied"].includes(permission)
      ? "姿勢センサーを利用できません。録画を開始すると動画と通過地点のみを記録します。"
      : "iPadを少し傾けて計測値を確認してください。表示が「—」の項目は未取得です。";
  } catch (error) {
    if (attempt !== generation) return;
    release();
    showStage("idle");
    byId("status").textContent = error.name === "NotAllowedError"
      ? "カメラが許可されていません。Safariのサイト設定でカメラを許可し、もう一度準備してください。"
      : "撮影を準備できませんでした。" + error.message;
  }
}

function download(id, blob, filename) {
  const link = byId(id);
  const url = URL.createObjectURL(blob);
  urls.push(url);
  link.href = url;
  link.download = filename;
}

function finish(chunks) {
  if (stage === "recording") {
    session.durationMs = Math.round(performance.now() - origin);
    session.endReason = "recorder-ended";
  }
  const type = recorder.mimeType || chunks[0]?.type;
  release();
  if (!chunks.length || !type) {
    showStage("idle");
    byId("status").textContent = "録画データを取得できませんでした。短い区間でもう一度撮影してください。";
    return;
  }
  session.videoFile = session.id + (type.includes("mp4") ? ".mp4" : ".webm");
  session.mimeType = type;
  const movie = new Blob(chunks, {type});
  download("movie", movie, session.videoFile);
  download("data", new Blob([JSON.stringify(session)], {type:"application/json"}), session.id + ".json");
  byId("clock").textContent = clock(session.durationMs);
  const readings = session.samples.filter(s => s.betaDeg !== null || s.gammaDeg !== null).length;
  const bearings = session.samples.filter(s => s.magneticHeadingDeg !== null).length;
  byId("summary").textContent = "録画 " + clock(session.durationMs) + " ／ 傾き " + readings + " 件 ／ 方角 " + bearings + " 件 ／ 通過地点 " + session.markers.length + " 件";
  if (session.endReason === "user") byId("status").textContent = "撮影を終了しました。下の2つのファイルを保存してください。";
  showStage("finished");
}

function start() {
  const options = ["video/mp4", "video/webm"].find(type => MediaRecorder.isTypeSupported(type));
  const track = stream.getVideoTracks()[0];
  const {width, height, frameRate, facingMode} = track.getSettings();
  try {
    recorder = new MediaRecorder(stream, options ? {mimeType: options} : undefined);
    const chunks = [];
    session = {
      schemaVersion: 1, id: "room-" + crypto.randomUUID(), startedAt: new Date().toISOString(),
      startPlace: byId("room").value.trim(), scaleReference: byId("reference").value.trim(),
      camera: {width, height, frameRate, facingMode: facingMode ?? null},
      orientationPermission: permission, initialScreenAngleDeg: orientation(),
      timeBasis: "tMs は録画開始要求からイベント受信までの単調時計による経過ミリ秒。映像フレームとの同期は近似。",
      axes: "alpha/beta/gamma は端末座標の Z/X/Y 軸回転（度）。magneticHeadingDeg は WebKit の磁北基準方位（度）。カメラ光軸への換算前。null は未取得。",
      samples: [], markers: [], screenRotations: []
    };
    recorder.ondataavailable = event => { if (event.data.size) chunks.push(event.data); };
    recorder.onstop = () => finish(chunks);
    recorder.onerror = () => interrupt("recorder-error", "録画中にエラーが発生しました。取得済みの部分を確認してください。");
    origin = performance.now();
    recorder.start(1000);
    if (latest && origin - latest.now < 1000) {
      session.samples.push({tMs: 0, observedBeforeStartMs: Math.round(origin - latest.now), ...latest.sample});
    }
    showStage("recording");
    byId("status").textContent = "録画中です。部屋を移動するときは通過地点を記録できます。";
    timer = setInterval(() => { byId("clock").textContent = clock(performance.now() - origin); }, 250);
  } catch (error) {
    release();
    showStage("idle");
    byId("status").textContent = "録画を開始できませんでした。" + error.message;
  }
}

function interrupt(reason, message) {
  if (stage === "recording") {
    session.durationMs = Math.round(performance.now() - origin);
    session.endReason = reason;
    showStage("stopping");
    if (recorder.state !== "inactive") recorder.stop();
  } else if (stage === "ready" || stage === "preparing") {
    release();
    showStage("idle");
  } else return;
  byId("status").textContent = message;
}

function rotationChanged() {
  if (stage === "recording") session.screenRotations.push({tMs: Math.round(performance.now() - origin), screenAngleDeg: orientation()});
}
if (screen.orientation?.addEventListener) screen.orientation.addEventListener("change", rotationChanged);
else window.addEventListener("orientationchange", rotationChanged);

byId("prepare").onclick = prepare;
byId("record").onclick = start;
byId("cancel").onclick = () => interrupt("cancel", "撮影準備を解除しました。");
byId("stop").onclick = () => interrupt("user", "動画をまとめています。");
document.addEventListener("visibilitychange", () => {
  if (document.hidden && stage !== "preparing") interrupt("background", "画面を離れたため、撮影を終了しました。");
});
byId("mark").onclick = () => {
  const input = byId("place");
  const label = input.value.trim() || "通過地点 " + (session.markers.length + 1);
  const tMs = Math.round(performance.now() - origin);
  session.markers.push({tMs, label});
  const point = document.createElement("li");
  point.textContent = clock(tMs) + "　" + label;
  byId("points").append(point);
  input.value = "";
};
byId("next").onclick = () => {
  urls.splice(0).forEach(url => URL.revokeObjectURL(url));
  for (const id of ["movie", "data"]) byId(id).removeAttribute("href");
  recorder = session = null;
  byId("points").replaceChildren();
  for (const id of ["place", "reference", "room"]) byId(id).value = "";
  byId("clock").textContent = "00:00";
  byId("status").textContent = "次の区間の開始地点を入力してください。";
  showStage("idle");
};
