"use strict";
const $ = id => document.getElementById(id);
const canvas = $("map"),
  ctx = canvas.getContext("2d");
const image = new Image();
let meta, state, camera = {
    x: 0,
    y: 0,
    zoom: 40
  },
  width = 1,
  height = 1,
  follow = false;
let initializing = false,
  selection = null,
  gesture = null,
  scheduled = false,
  connected = false;
const labels = {
  tracking: "추적 중",
  uncertain: "위치 불확실",
  waiting: "대기 중",
  initializing: "초기화 중",
  stale: "데이터 지연"
};
const number = (n, d = 2) => Number.isFinite(n) ? n.toFixed(d) : "—";
const timeLabel = s => `${Math.floor(s/60)}:${String(Math.floor(s%60)).padStart(2,"0")}`;

function toast(message) {
  $("toast").textContent = message;
  $("toast").hidden = false;
  clearTimeout(toast.timer);
  toast.timer = setTimeout(() => $("toast").hidden = true, 6000);
}
async function post(path, data) {
  const r = await fetch(path, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      "X-Track-Monitor": "1"
    },
    body: JSON.stringify(data)
  });
  const j = await r.json();
  if (!r.ok) throw Error(j.error || "요청을 처리하지 못했습니다.");
  return j;
}

function invalid() {
  if (!scheduled) {
    scheduled = true;
    requestAnimationFrame(() => {
      scheduled = false;
      draw();
    });
  }
}

function screen(x, y) {
  return [width / 2 + (x - camera.x) * camera.zoom, height / 2 - (y - camera.y) * camera.zoom];
}

function world(x, y) {
  return [camera.x + (x - width / 2) / camera.zoom, camera.y - (y - height / 2) / camera.zoom];
}

function resize() {
  const r = canvas.getBoundingClientRect();
  width = r.width;
  height = r.height;
  const d = window.devicePixelRatio || 1;
  canvas.width = Math.round(width * d);
  canvas.height = Math.round(height * d);
  ctx.setTransform(d, 0, 0, d, 0, 0);
  invalid();
}

function fit() {
  if (!meta) return;
  const [x, y, a] = meta.origin;
  const w = meta.width * meta.resolution,
    h = meta.height * meta.resolution;
  const c = Math.cos(a),
    s = Math.sin(a);
  camera.x = x + c * w / 2 - s * h / 2;
  camera.y = y + s * w / 2 + c * h / 2;
  camera.zoom = Math.min((width - 80) / (Math.abs(c * w) + Math.abs(s * h)), (height - 110) / (Math.abs(s * w) + Math.abs(c * h)));
  setFollow(false);
  invalid();
}

function setFollow(value) {
  follow = value;
  $("follow").setAttribute("aria-pressed", String(follow));
  invalid();
}

function zoom(factor, x = width / 2, y = height / 2) {
  const old = world(x, y);
  camera.zoom = Math.max(8, Math.min(700, camera.zoom * factor));
  const next = world(x, y);
  camera.x += old[0] - next[0];
  camera.y += old[1] - next[1];
  invalid();
}

function vehicle(p, color, alpha = 1) {
  const [x, y] = screen(p[0], p[1]);
  ctx.save();
  ctx.translate(x, y);
  ctx.rotate(-p[2]);
  ctx.globalAlpha = alpha;
  ctx.fillStyle = color;
  ctx.strokeStyle = "#fff";
  ctx.lineWidth = 1.5;
  const l = Math.max(14, .57 * camera.zoom),
    w = Math.max(8, .29 * camera.zoom);
  ctx.beginPath();
  ctx.roundRect(-l / 2, -w / 2, l, w, 3);
  ctx.fill();
  ctx.stroke();
  ctx.strokeStyle = "#fff";
  ctx.lineWidth = 1.5;
  ctx.beginPath();
  ctx.moveTo(-l * .15, 0);
  ctx.lineTo(l * .34, 0);
  ctx.lineTo(l * .16, -w * .23);
  ctx.moveTo(l * .34, 0);
  ctx.lineTo(l * .16, w * .23);
  ctx.stroke();
  ctx.restore();
}

function ellipse() {
  if (!state?.covariance || !state.pose) return;
  const c = state.covariance,
    a = c[0][0],
    b = c[0][1],
    d = c[1][1];
  const root = Math.sqrt(Math.max(0, (a - d) ** 2 + 4 * b * b));
  const major = Math.sqrt(Math.max(0, (a + d + root) / 2)) * 2,
    minor = Math.sqrt(Math.max(0, (a + d - root) / 2)) * 2;
  const p = screen(...state.pose);
  ctx.save();
  ctx.translate(...p);
  ctx.rotate(-.5 * Math.atan2(2 * b, a - d));
  ctx.fillStyle = "#4f7fe81a";
  ctx.strokeStyle = "#4f7fe866";
  ctx.setLineDash([4, 4]);
  ctx.beginPath();
  ctx.ellipse(0, 0, major * camera.zoom, minor * camera.zoom, 0, 0, 2 * Math.PI);
  ctx.fill();
  ctx.stroke();
  ctx.restore();
}

function draw() {
  ctx.clearRect(0, 0, width, height);
  ctx.fillStyle = "#f4f7fb";
  ctx.fillRect(0, 0, width, height);
  if (!meta) return;
  if (follow && state?.pose) {
    camera.x = state.pose[0];
    camera.y = state.pose[1];
  }
  ctx.save();
  ctx.translate(width / 2, height / 2);
  ctx.scale(camera.zoom, -camera.zoom);
  ctx.translate(-camera.x, -camera.y);
  ctx.strokeStyle = "#e3e9f1";
  ctx.lineWidth = 1 / camera.zoom;
  const lo = world(0, height),
    hi = world(width, 0);
  for (let x = Math.floor(lo[0]); x < hi[0]; x++) {
    ctx.beginPath();
    ctx.moveTo(x, lo[1]);
    ctx.lineTo(x, hi[1]);
    ctx.stroke();
  }
  for (let y = Math.floor(lo[1]); y < hi[1]; y++) {
    ctx.beginPath();
    ctx.moveTo(lo[0], y);
    ctx.lineTo(hi[0], y);
    ctx.stroke();
  }
  ctx.save();
  ctx.translate(meta.origin[0], meta.origin[1]);
  ctx.rotate(meta.origin[2]);
  ctx.scale(meta.resolution, -meta.resolution);
  ctx.imageSmoothingEnabled = false;
  if (image.complete && image.naturalWidth) ctx.drawImage(image, 0, -meta.height);
  ctx.restore();
  ctx.restore();
  if (state) {
    if ($("show-path").checked) {
      ctx.lineWidth = 2;
      ctx.strokeStyle = "#12a88cbb";
      ctx.beginPath();
      let segment = null;
      for (const p of state.path) {
        const q = screen(p[0], p[1]);
        if (p[3] !== segment) {
          ctx.moveTo(...q);
          segment = p[3];
        } else ctx.lineTo(...q);
      }
      ctx.stroke();
    }
    if ($("show-covariance").checked) ellipse();
    if ($("show-scan").checked) {
      ctx.fillStyle = state.status === "stale" ? "#9ba8b8" : "#ed765dbb";
      for (const p of state.scan_points) {
        const [x, y] = screen(p[0], p[1]);
        ctx.fillRect(x - 1.2, y - 1.2, 2.4, 2.4);
      }
    }
    if (state.pose) vehicle(state.pose, state.status === "tracking" ? "#2459d3" : state.status === "stale" ? "#8190a4" : "#bf8d2c", .95);
  }
  if (selection) {
    vehicle([selection.x, selection.y, selection.yaw], "#8857dc", .8);
    const q = screen(selection.x, selection.y),
      r = screen(selection.x + Math.cos(selection.yaw), selection.y + Math.sin(selection.yaw));
    ctx.strokeStyle = "#8857dc";
    ctx.setLineDash([4, 3]);
    ctx.beginPath();
    ctx.moveTo(...q);
    ctx.lineTo(...r);
    ctx.stroke();
    ctx.setLineDash([]);
  }
  const meter = [.1, .2, .5, 1, 2, 5, 10].find(v => v * camera.zoom >= 60) || 10;
  $("scale-line").style.width = `${meter*camera.zoom}px`;
  $("scale-label").textContent = `${meter} m`;
}

function render(s) {
  state = s;
  const local = s.status || "waiting";
  $("status").textContent = labels[local] || local;
  $("status").className = `badge ${local}`;
  $("reason").textContent = s.reason;
  $("hint").textContent = initializing ? "차량 중심을 누르고, 차량의 앞 방향으로 드래그하세요." : local === "tracking" ? "지도와 센서의 벽 모양이 겹치는지 확인하세요." : s.reason;
  const fit = s.agreement?.within_20cm_fraction;
  $("agreement").textContent = Number.isFinite(fit) ? `${Math.round(fit*100)}%` : "—";
  $("agreement-fill").style.width = `${(fit||0)*100}%`;
  $("agreement-fill").style.background = local === "tracking" ? "#13a790" : "#d8a348";
  $("x").textContent = s.pose ? `${number(s.pose[0])} m` : "—";
  $("y").textContent = s.pose ? `${number(s.pose[1])} m` : "—";
  $("yaw").textContent = s.pose ? `${number(s.pose[2]*180/Math.PI,1)}°` : "—";
  $("uncertainty").textContent = s.covariance ? `추정 표준편차: 위치 ${number(Math.sqrt(Math.max(s.covariance[0][0],s.covariance[1][1])))}m · 방향 ${number(Math.sqrt(s.covariance[2][2])*180/Math.PI,1)}°` : s.source === "recorded_slam" ? "지도 제작 시 계산한 궤적입니다. AMCL 공분산은 없습니다." : "추정 오차 범위는 위치 추정이 시작되면 표시됩니다.";
  const historical = s.source !== "live" && s.playback?.paused;
  const fresh = k => s.telemetry[k] && (s.telemetry[k].age_s < 1 || historical) ? s.telemetry[k].values : {};
  const v = fresh("vehicle"),
    c = fresh("command"),
    p = fresh("prediction");
  $("speed").textContent = number(v.speed_mps);
  $("command-speed").textContent = Number.isFinite(c.speed_mps) ? `${number(c.speed_mps)} m/s` : "—";
  $("prediction-speed").textContent = Number.isFinite(p.speed_mps) ? `${number(p.speed_mps)} m/s` : "—";
  $("steering").textContent = Number.isFinite(c.steering_rad) ? `${number(c.steering_rad,3)} rad` : "—";
  $("current").textContent = Number.isFinite(v.motor_current_a) ? `${number(v.motor_current_a,1)} A` : "—";
  $("voltage").textContent = Number.isFinite(v.voltage_v) ? `${number(v.voltage_v,1)} V` : "—";
  $("fault").textContent = Number.isFinite(v.fault_code) ? v.fault_code === 0 ? "0 · 기록된 오류 없음" : `${v.fault_code} · 오류 감지` : "—";
  $("fault").style.color = v.fault_code > 0 ? "#c3544d" : "";
  const age = x => Number.isFinite(x) ? `${number(x,2)}초 전` : "수신 대기";
  $("scan-age").textContent = s.source === "recorded_slam" ? "과거 센서 기록" : historical ? "일시정지" : age(s.scan_age_s);
  $("frame-age").textContent = historical ? "일시정지" : age(s.frame_age_s);
  if (s.playback) {
    $("play-pause").textContent = s.playback.paused ? "재생" : "일시정지";
    $("replay-progress").max = s.playback.duration_s;
    $("replay-progress").value = s.playback.elapsed_s;
    $("replay-time").textContent = `${timeLabel(s.playback.elapsed_s)} / ${timeLabel(s.playback.duration_s)}`;
    $("replay-rate").value = String(s.playback.rate);
  }
  invalid();
}

function cancelInitial() {
  selection = null;
  initializing = false;
  canvas.classList.remove("initializing");
  $("initial-panel").hidden = true;
  $("initialize").textContent = "시작 위치 지정";
  if (state) render(state);
  invalid();
}
canvas.addEventListener("pointerdown", e => {
  const r = canvas.getBoundingClientRect(),
    x = e.clientX - r.left,
    y = e.clientY - r.top;
  canvas.setPointerCapture(e.pointerId);
  canvas.focus();
  if (initializing) {
    const p = world(x, y);
    selection = {
      x: p[0],
      y: p[1],
      yaw: 0
    };
    gesture = {
      type: "initial",
      x,
      y
    };
    $("initial-panel").hidden = true;
  } else {
    gesture = {
      type: "pan",
      x,
      y,
      cx: camera.x,
      cy: camera.y
    };
    setFollow(false);
  }
  invalid();
});
canvas.addEventListener("pointermove", e => {
  if (!gesture) return;
  const r = canvas.getBoundingClientRect(),
    x = e.clientX - r.left,
    y = e.clientY - r.top;
  if (gesture.type === "initial") {
    const p = world(x, y);
    selection.yaw = Math.atan2(p[1] - selection.y, p[0] - selection.x);
  } else {
    camera.x = gesture.cx - (x - gesture.x) / camera.zoom;
    camera.y = gesture.cy + (y - gesture.y) / camera.zoom;
  }
  invalid();
});
canvas.addEventListener("pointerup", e => {
  if (gesture?.type === "initial") {
    const r = canvas.getBoundingClientRect();
    if (Math.hypot(e.clientX - r.left - gesture.x, e.clientY - r.top - gesture.y) < 15) {
      selection = null;
      toast("방향을 정할 수 있도록 조금 더 길게 드래그하세요.");
    } else {
      $("initial-coordinates").textContent = `X ${number(selection.x)}m / Y ${number(selection.y)}m / ${number(selection.yaw*180/Math.PI,1)}°`;
      $("initial-panel").hidden = false;
    }
  }
  gesture = null;
  invalid();
});
canvas.addEventListener("pointercancel", () => {
  gesture = null;
});
canvas.addEventListener("wheel", e => {
  e.preventDefault();
  const r = canvas.getBoundingClientRect();
  zoom(Math.exp(-e.deltaY * .001), e.clientX - r.left, e.clientY - r.top);
}, {
  passive: false
});
$("initialize").onclick = () => {
  if (initializing) {
    cancelInitial();
    return;
  }
  initializing = true;
  selection = null;
  canvas.classList.add("initializing");
  $("initialize").textContent = "위치 지정 취소";
  $("hint").textContent = "차량 중심을 누르고, 차량의 앞 방향으로 드래그하세요.";
  setFollow(false);
};
$("cancel-initial").onclick = cancelInitial;
$("send-initial").onclick = async () => {
  if (!selection) return;
  $("send-initial").disabled = true;
  try {
    await post("/api/initialpose", selection);
    cancelInitial();
    toast("초기 위치를 보냈습니다. 벽과 라이다 점이 겹치는지 확인하세요.");
  } catch (e) {
    toast(e.message);
  } finally {
    $("send-initial").disabled = false;
  }
};
$("fit").onclick = fit;
$("zoom-in").onclick = () => zoom(1.3);
$("zoom-out").onclick = () => zoom(1 / 1.3);
$("follow").onclick = () => setFollow(!follow);
for (const id of ["show-scan", "show-path", "show-covariance"]) $(id).onchange = invalid;
$("clear-path").onclick = () => post("/api/clear_path", {}).catch(e => toast(e.message));
$("play-pause").onclick = () => post("/api/playback", {
  action: state?.playback?.paused ? "play" : "pause"
}).catch(e => toast(e.message));
$("restart").onclick = () => post("/api/playback", {
  action: "restart"
}).catch(e => toast(e.message));
$("replay-rate").onchange = () => post("/api/playback", {
  action: "rate",
  value: Number($("replay-rate").value)
}).catch(e => toast(e.message));
document.addEventListener("keydown", e => {
  if (e.key === "Escape") cancelInitial();
  if (e.target.tagName === "SELECT" || e.target.tagName === "INPUT") return;
  if (e.key === "Home") {
    e.preventDefault();
    fit();
  }
  if (e.key.toLowerCase() === "f") setFollow(!follow);
});
new ResizeObserver(resize).observe(canvas.parentElement);
async function poll() {
  try {
    const r = await fetch("/api/state");
    if (!r.ok) throw Error("연결 실패");
    render(await r.json());
    connected = true;
    $("connection").textContent = "화면 연결됨";
    $("connection").className = "connection online";
  } catch (e) {
    connected = false;
    $("connection").textContent = "연결 끊김 · 재연결 중";
    $("connection").className = "connection";
    $("status").textContent = "연결 끊김";
    $("status").className = "badge stale";
    $("reason").textContent = "모니터 서버 또는 SSH 연결을 확인하세요. 지도는 마지막으로 받은 상태입니다.";
    for (const id of ["speed", "command-speed", "prediction-speed", "steering", "current", "voltage", "fault"]) $(id).textContent = "—";
    if (state) {
      state.status = "stale";
      invalid();
    }
  } finally {
    setTimeout(poll, document.hidden ? 1000 : connected ? 200 : 1500);
  }
}
async function start() {
  try {
    const r = await fetch("/api/map");
    if (!r.ok) throw Error("지도 설정을 읽지 못했습니다.");
    meta = await r.json();
    $("map-name").textContent = meta.name;
    $("map-info").textContent = `${number(meta.width*meta.resolution,2)} × ${number(meta.height*meta.resolution,2)} m · 해상도 ${number(meta.resolution*100,0)} cm`;
    $("source").textContent = {
      live: "LIVE · AMCL",
      model25_causal: "LIVE · 모델25 지도 정합",
      rosbag: "ROS BAG · AMCL",
      recorded_slam: "SLAM 기록 재생",
      preview: "지도 미리보기"
    } [meta.source] || meta.source;
    $("initialize").disabled = !meta.can_initialize;
    $("replay").hidden = !meta.can_playback;
    $("restart").hidden = meta.source !== "recorded_slam";
    if (meta.source !== "live") {
      $("source-note").hidden = false;
      $("source-note").textContent = meta.source === "model25_causal" ? "모델25의 현재·과거 라이다 기반 지도 정합 추정입니다. AMCL이나 정답 위치가 아닙니다. 시작 위치는 차량을 정지한 상태에서 지정하세요." : meta.source === "recorded_slam" ? "과거 지도 제작 시 계산한 SLAM 궤적과 실제 라이다를 재생하고 있습니다. 새 주행의 AMCL 위치 추정 결과가 아닙니다." : meta.source === "rosbag" ? "저장된 센서 기록으로 AMCL 위치 추정을 재실행하고 있습니다. 실시간 차량에 연결된 화면이 아닙니다." : "지도 미리보기입니다. 센서와 차량 위치는 아직 연결되지 않았습니다.";
    }
    image.onload = () => {
      resize();
      fit();
    };
    image.src = "/map.png";
    await poll();
  } catch (e) {
    toast(e.message);
    $("hint").textContent = e.message;
  }
}
start();
