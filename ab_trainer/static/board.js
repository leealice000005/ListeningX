/* Second-screen handwriting board — shares handwriting.json with main window. */
(() => {
  const CHANNEL = "listening-ripper-board";
  const INK_COLOR = "#4a3f35";
  const INK_SIZES = { thin: 1.25, mid: 2.25, thick: 3.6 };
  const INK_MIN_DIST2 = 0.000036;
  const ERASER_R = 0.03;
  const INK_DEBOUNCE_MS = 700;

  const canvas = document.getElementById("boardCanvas");
  const stage = document.getElementById("boardStage");
  const segLabel = document.getElementById("boardSegLabel");
  const textEl = document.getElementById("boardText");
  const statusEl = document.getElementById("boardStatus");
  const hintEl = document.getElementById("boardHint");
  const btnPen = document.getElementById("boardPen");
  const btnEraser = document.getElementById("boardEraser");
  const btnClear = document.getElementById("boardClear");
  const btnThin = document.getElementById("boardThin");
  const btnMid = document.getElementById("boardMid");
  const btnThick = document.getElementById("boardThick");

  let lessonId = null;
  let segmentId = null;
  let page = { width: 1, height: 1, strokes: [] };
  let inkTool = "pen";
  let inkSize = "mid";
  let inkDrawing = false;
  let activePointerId = null;
  let currentStroke = null;
  let dirty = false;
  let saveTimer = null;
  let saving = false;
  let ignoreRemoteUntil = 0;
  let mainAlive = true;

  const bc =
    typeof BroadcastChannel !== "undefined"
      ? new BroadcastChannel(CHANNEL)
      : null;

  function setStatus(msg) {
    if (statusEl) statusEl.textContent = msg || "";
  }

  function parseHash() {
    const raw = location.hash.replace(/^#/, "");
    const params = new URLSearchParams(raw.includes("=") ? raw : "");
    const lesson = params.get("lesson");
    const segment = params.get("segment");
    return {
      lesson: lesson ? decodeURIComponent(lesson) : null,
      segment: segment != null && segment !== "" ? Number(segment) : null,
    };
  }

  function writeHash() {
    if (!lessonId || segmentId == null) return;
    const next = `#lesson=${encodeURIComponent(lessonId)}&segment=${encodeURIComponent(
      String(segmentId)
    )}`;
    if (location.hash !== next) history.replaceState(null, "", next);
  }

  function post(msg) {
    const payload = { ...msg, source: "board", ts: Date.now() };
    try {
      bc?.postMessage(payload);
    } catch (_) {
      /* ignore */
    }
    try {
      if (window.opener && !window.opener.closed) {
        window.opener.postMessage({ channel: CHANNEL, ...payload }, location.origin);
      }
    } catch (_) {
      /* ignore */
    }
  }

  function emptyPage() {
    return { width: 1, height: 1, strokes: [] };
  }

  function clonePage(p) {
    return {
      width: p?.width || 1,
      height: p?.height || 1,
      strokes: Array.isArray(p?.strokes)
        ? p.strokes.map((s) => ({
            tool: s.tool || "pen",
            color: s.color || INK_COLOR,
            size: s.size || "mid",
            points: Array.isArray(s.points)
              ? s.points.map((pt) => [...pt])
              : [],
          }))
        : [],
    };
  }

  function setTool(tool) {
    inkTool = tool === "eraser" ? "eraser" : "pen";
    btnPen?.setAttribute("aria-pressed", inkTool === "pen" ? "true" : "false");
    btnEraser?.setAttribute("aria-pressed", inkTool === "eraser" ? "true" : "false");
    canvas.classList.toggle("is-eraser", inkTool === "eraser");
  }

  function setSize(size) {
    if (size !== "thin" && size !== "mid" && size !== "thick") size = "mid";
    inkSize = size;
    btnThin?.setAttribute("aria-pressed", inkSize === "thin" ? "true" : "false");
    btnMid?.setAttribute("aria-pressed", inkSize === "mid" ? "true" : "false");
    btnThick?.setAttribute("aria-pressed", inkSize === "thick" ? "true" : "false");
  }

  function updateHint(e) {
    if (!hintEl || !e) return;
    const t = e.pointerType || "?";
    const p = typeof e.pressure === "number" ? e.pressure : NaN;
    hintEl.textContent = `${t} · ${Number.isFinite(p) ? p.toFixed(2) : "—"}`;
  }

  function strokeWidthFor(sizeKey, pressure) {
    const base = INK_SIZES[sizeKey] || INK_SIZES.mid;
    const p = Number.isFinite(pressure) && pressure > 0 ? pressure : 0.5;
    return base * (0.78 + 0.44 * Math.min(1, Math.max(0, p)));
  }

  function drawStroke(ctx, stroke, w, h) {
    const pts = stroke.points || [];
    if (pts.length < 2) return;
    ctx.lineCap = "round";
    ctx.lineJoin = "round";
    ctx.strokeStyle = stroke.color || INK_COLOR;
    const sizeKey = stroke.size || "mid";
    if (pts.length === 2) {
      ctx.beginPath();
      ctx.lineWidth = strokeWidthFor(sizeKey, pts[1][2] != null ? pts[1][2] : pts[0][2]);
      ctx.moveTo(pts[0][0] * w, pts[0][1] * h);
      ctx.lineTo(pts[1][0] * w, pts[1][1] * h);
      ctx.stroke();
      return;
    }
    for (let i = 1; i < pts.length - 1; i++) {
      const p0 = pts[i - 1];
      const p1 = pts[i];
      const p2 = pts[i + 1];
      ctx.beginPath();
      ctx.lineWidth = strokeWidthFor(sizeKey, p1[2] != null ? p1[2] : 0.5);
      ctx.moveTo(((p0[0] + p1[0]) / 2) * w, ((p0[1] + p1[1]) / 2) * h);
      ctx.quadraticCurveTo(p1[0] * w, p1[1] * h, ((p1[0] + p2[0]) / 2) * w, ((p1[1] + p2[1]) / 2) * h);
      ctx.stroke();
    }
  }

  function redraw() {
    const ctx = canvas.getContext("2d");
    if (!ctx) return;
    ctx.clearRect(0, 0, canvas.width, canvas.height);
    for (const stroke of page.strokes || []) drawStroke(ctx, stroke, canvas.width, canvas.height);
  }

  function resizeCanvas() {
    const rect = stage.getBoundingClientRect();
    const dpr = Math.min(window.devicePixelRatio || 1, 2);
    const cssW = Math.max(1, Math.floor(rect.width));
    const cssH = Math.max(1, Math.floor(rect.height));
    canvas.style.width = `${cssW}px`;
    canvas.style.height = `${cssH}px`;
    const bw = Math.max(1, Math.floor(cssW * dpr));
    const bh = Math.max(1, Math.floor(cssH * dpr));
    if (canvas.width !== bw || canvas.height !== bh) {
      canvas.width = bw;
      canvas.height = bh;
    }
    page.width = cssW;
    page.height = cssH;
    redraw();
    return { cssW, cssH };
  }

  function eraseNear(nx, ny) {
    const r2 = ERASER_R * ERASER_R;
    const next = [];
    for (const stroke of page.strokes || []) {
      let buf = [];
      const flush = () => {
        if (buf.length >= 2) {
          next.push({
            tool: stroke.tool || "pen",
            color: stroke.color || INK_COLOR,
            size: stroke.size || "mid",
            points: buf,
          });
        }
        buf = [];
      };
      for (const pt of stroke.points || []) {
        const dx = pt[0] - nx;
        const dy = pt[1] - ny;
        if (dx * dx + dy * dy > r2) buf.push(pt);
        else flush();
      }
      flush();
    }
    page.strokes = next;
  }

  function pushPoint(stroke, pt) {
    const pts = stroke.points;
    if (!pts.length) {
      pts.push(pt);
      return true;
    }
    const last = pts[pts.length - 1];
    const dx = pt[0] - last[0];
    const dy = pt[1] - last[1];
    if (dx * dx + dy * dy < INK_MIN_DIST2) {
      last[2] = pt[2];
      return false;
    }
    pts.push(pt);
    return true;
  }

  function pointFromEvent(e) {
    const rect = canvas.getBoundingClientRect();
    const nx = (e.clientX - rect.left) / Math.max(1, rect.width);
    const ny = (e.clientY - rect.top) / Math.max(1, rect.height);
    const pressure = typeof e.pressure === "number" ? e.pressure : 0.5;
    return [Math.min(1, Math.max(0, nx)), Math.min(1, Math.max(0, ny)), pressure];
  }

  function markDirty() {
    dirty = true;
    setStatus("Saving…");
    if (saveTimer) clearTimeout(saveTimer);
    saveTimer = setTimeout(() => {
      saveNow();
    }, INK_DEBOUNCE_MS);
  }

  async function saveNow() {
    if (!lessonId || segmentId == null || !dirty || saving) return;
    saving = true;
    dirty = false;
    const payload = {
      pages: [
        {
          segment_id: Number(segmentId),
          width: page.width || 1,
          height: page.height || 1,
          strokes: page.strokes || [],
        },
      ],
    };
    try {
      const res = await fetch(
        `/api/lessons/${encodeURIComponent(lessonId)}/handwriting`,
        {
          method: "PUT",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(payload),
        }
      );
      if (!res.ok) throw new Error("save failed");
      ignoreRemoteUntil = Date.now() + 400;
      post({ type: "ink-saved", lessonId, segmentId: Number(segmentId) });
      setStatus("Saved");
      setTimeout(() => {
        if (statusEl.textContent === "Saved") setStatus("");
      }, 1000);
    } catch (err) {
      console.error(err);
      dirty = true;
      setStatus("Save failed");
    } finally {
      saving = false;
      if (dirty) markDirty();
    }
  }

  async function flushSave() {
    if (saveTimer) {
      clearTimeout(saveTimer);
      saveTimer = null;
    }
    if (dirty) await saveNow();
  }

  function commitStroke() {
    if (!inkDrawing) {
      currentStroke = null;
      activePointerId = null;
      return;
    }
    if (
      inkTool === "pen" &&
      currentStroke &&
      currentStroke.points &&
      currentStroke.points.length >= 2
    ) {
      page.strokes.push(currentStroke);
      markDirty();
      redraw();
    }
    inkDrawing = false;
    currentStroke = null;
    activePointerId = null;
  }

  function updateMeta(text) {
    if (segmentId == null) {
      segLabel.textContent = "—";
      textEl.textContent = "打开主窗口并选择一句字幕";
      textEl.title = "";
      document.title = "Listening Ripper X · 大画板";
      return;
    }
    segLabel.textContent = `第 ${segmentId} 句`;
    const t = String(text || "").trim() || "(无英文)";
    textEl.textContent = t;
    textEl.title = t;
    document.title = `第 ${segmentId} 句 · 大画板`;
  }

  async function loadPageForSegment(sid) {
    if (!lessonId || sid == null) {
      page = emptyPage();
      redraw();
      return;
    }
    try {
      const res = await fetch(
        `/api/lessons/${encodeURIComponent(lessonId)}/handwriting`
      );
      const data = await res.json();
      const found = (data.pages || []).find(
        (p) => p && Number(p.segment_id) === Number(sid)
      );
      page = found
        ? clonePage(found)
        : emptyPage();
    } catch (err) {
      console.error(err);
      page = emptyPage();
      setStatus("Load failed");
    }
    resizeCanvas();
  }

  async function focusSegment({ lesson, segment, text }) {
    const nextLesson = lesson || lessonId;
    const nextSeg = segment != null ? Number(segment) : segmentId;
    if (!nextLesson || nextSeg == null || Number.isNaN(nextSeg)) return;

    commitStroke();
    await flushSave();

    const changed =
      String(nextLesson) !== String(lessonId) || Number(nextSeg) !== Number(segmentId);
    lessonId = String(nextLesson);
    segmentId = Number(nextSeg);
    writeHash();
    updateMeta(text);
    if (changed || !page.strokes.length) {
      await loadPageForSegment(segmentId);
    } else {
      resizeCanvas();
    }
    mainAlive = true;
  }

  async function applyFocusMessage(msg) {
    await focusSegment({
      lesson: msg.lessonId,
      segment: msg.segmentId,
      text: msg.text,
    });
  }

  function onRemoteMessage(msg) {
    if (!msg || msg.source === "board") return;
    if (msg.type === "main-unloaded") {
      mainAlive = false;
      setStatus("主窗口已刷新，请重新打开大画板");
      return;
    }
    if (msg.type === "focus-segment") {
      applyFocusMessage(msg);
      return;
    }
    if (msg.type === "ink-saved") {
      if (Date.now() < ignoreRemoteUntil) return;
      if (
        lessonId &&
        String(msg.lessonId) === String(lessonId) &&
        Number(msg.segmentId) === Number(segmentId) &&
        !inkDrawing
      ) {
        loadPageForSegment(segmentId);
      }
    }
  }

  bc?.addEventListener("message", (ev) => onRemoteMessage(ev.data));
  window.addEventListener("message", (ev) => {
    if (ev.origin !== location.origin) return;
    const data = ev.data;
    if (!data || data.channel !== CHANNEL) return;
    onRemoteMessage(data);
  });

  canvas.addEventListener("pointerdown", (e) => {
    if (!lessonId || segmentId == null) {
      setStatus("请先在主屏选择一句");
      return;
    }
    if (e.pointerType === "touch" && e.isPrimary === false) return;
    e.preventDefault();
    updateHint(e);
    try {
      canvas.setPointerCapture(e.pointerId);
    } catch (_) {
      /* ignore */
    }
    inkDrawing = true;
    activePointerId = e.pointerId;
    resizeCanvas();
    const pt = pointFromEvent(e);
    if (inkTool === "eraser") {
      eraseNear(pt[0], pt[1]);
      redraw();
      markDirty();
      currentStroke = null;
    } else {
      currentStroke = {
        tool: "pen",
        color: INK_COLOR,
        size: inkSize || "mid",
        points: [pt],
      };
    }
  });

  canvas.addEventListener("pointermove", (e) => {
    if (!inkDrawing) return;
    if (activePointerId != null && e.pointerId !== activePointerId) return;
    if (e.buttons === 0) {
      commitStroke();
      return;
    }
    e.preventDefault();
    updateHint(e);
    const pt = pointFromEvent(e);
    if (inkTool === "eraser") {
      eraseNear(pt[0], pt[1]);
      redraw();
      markDirty();
      return;
    }
    if (!currentStroke) return;
    if (!pushPoint(currentStroke, pt)) return;
    const ctx = canvas.getContext("2d");
    if (!ctx) return;
    const w = canvas.width;
    const h = canvas.height;
    const pts = currentStroke.points;
    const n = pts.length;
    ctx.lineCap = "round";
    ctx.lineJoin = "round";
    ctx.strokeStyle = INK_COLOR;
    if (n >= 3) {
      const p0 = pts[n - 3];
      const p1 = pts[n - 2];
      const p2 = pts[n - 1];
      ctx.beginPath();
      ctx.lineWidth = strokeWidthFor(currentStroke.size, p1[2]);
      ctx.moveTo(((p0[0] + p1[0]) / 2) * w, ((p0[1] + p1[1]) / 2) * h);
      ctx.quadraticCurveTo(p1[0] * w, p1[1] * h, ((p1[0] + p2[0]) / 2) * w, ((p1[1] + p2[1]) / 2) * h);
      ctx.stroke();
    } else if (n === 2) {
      ctx.beginPath();
      ctx.lineWidth = strokeWidthFor(currentStroke.size, pts[1][2]);
      ctx.moveTo(pts[0][0] * w, pts[0][1] * h);
      ctx.lineTo(pts[1][0] * w, pts[1][1] * h);
      ctx.stroke();
    }
  });

  const endStroke = (e) => {
    if (!inkDrawing) return;
    if (activePointerId != null && e && e.pointerId != null && e.pointerId !== activePointerId) {
      return;
    }
    if (e) {
      updateHint(e);
      try {
        canvas.releasePointerCapture(e.pointerId);
      } catch (_) {
        /* ignore */
      }
    }
    commitStroke();
  };

  canvas.addEventListener("pointerup", endStroke);
  canvas.addEventListener("pointercancel", endStroke);
  canvas.addEventListener("lostpointercapture", (e) => {
    if (inkDrawing) endStroke(e);
  });

  btnPen?.addEventListener("click", () => setTool("pen"));
  btnEraser?.addEventListener("click", () => setTool("eraser"));
  btnThin?.addEventListener("click", () => setSize("thin"));
  btnMid?.addEventListener("click", () => setSize("mid"));
  btnThick?.addEventListener("click", () => setSize("thick"));
  btnClear?.addEventListener("click", async () => {
    if (!lessonId || segmentId == null) return;
    commitStroke();
    page = emptyPage();
    resizeCanvas();
    markDirty();
    await flushSave();
  });

  window.addEventListener("resize", () => resizeCanvas());
  if (typeof ResizeObserver !== "undefined") {
    new ResizeObserver(() => resizeCanvas()).observe(stage);
  }

  window.addEventListener("beforeunload", () => {
    commitStroke();
    if (dirty && lessonId && segmentId != null) {
      const body = JSON.stringify({
        pages: [
          {
            segment_id: Number(segmentId),
            width: page.width || 1,
            height: page.height || 1,
            strokes: page.strokes || [],
          },
        ],
      });
      try {
        fetch(`/api/lessons/${encodeURIComponent(lessonId)}/handwriting`, {
          method: "PUT",
          headers: { "Content-Type": "application/json" },
          body,
          keepalive: true,
        });
      } catch (_) {
        /* ignore */
      }
    }
  });

  window.addEventListener("hashchange", () => {
    const h = parseHash();
    if (h.lesson && h.segment != null) {
      focusSegment({ lesson: h.lesson, segment: h.segment, text: textEl.textContent });
    }
  });

  // Boot
  setTool("pen");
  setSize("mid");
  resizeCanvas();
  const boot = parseHash();
  if (boot.lesson && boot.segment != null) {
    focusSegment({ lesson: boot.lesson, segment: boot.segment, text: "" }).then(
      async () => {
        // Fill English text from segments API
        try {
          const res = await fetch(
            `/api/lessons/${encodeURIComponent(boot.lesson)}/segments`
          );
          const data = await res.json();
          const seg = (data.segments || []).find(
            (s) => Number(s.id) === Number(boot.segment)
          );
          if (seg) updateMeta(seg.edited_text || seg.text || "");
        } catch (_) {
          /* ignore */
        }
        post({ type: "request-state" });
      }
    );
  } else {
    post({ type: "request-state" });
    setStatus("等待主屏…");
  }
})();
