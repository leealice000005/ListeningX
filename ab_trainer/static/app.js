(() => {
  const PAD_BEFORE0 = 0.5;
  const PAD_AFTER0 = 0.7;
  const NOTES_DEBOUNCE_MS = 700;

  const libraryView = document.getElementById("libraryView");
  const trainerView = document.getElementById("trainerView");
  const lessonList = document.getElementById("lessonList");
  const libraryEmpty = document.getElementById("libraryEmpty");
  const categoryEmpty = document.getElementById("categoryEmpty");
  const categoriesHome = document.getElementById("categoriesHome");
  const categoryDetail = document.getElementById("categoryDetail");
  const categoryList = document.getElementById("categoryList");
  const categoryDetailTitle = document.getElementById("categoryDetailTitle");
  const drillList = document.getElementById("drillList");
  const drillEmpty = document.getElementById("drillEmpty");
  const btnNewDrill = document.getElementById("btnNewDrill");
  const drillModal = document.getElementById("drillModal");
  const drillModalTitle = document.getElementById("drillModalTitle");
  const drillModalSummary = document.getElementById("drillModalSummary");
  const drillPackSelect = document.getElementById("drillPackSelect");
  const drillModalMsg = document.getElementById("drillModalMsg");
  const btnCloseDrillModal = document.getElementById("btnCloseDrillModal");
  const btnCancelDrillModal = document.getElementById("btnCancelDrillModal");
  const btnConfirmDrillAdd = document.getElementById("btnConfirmDrillAdd");
  const btnAddToDrill = document.getElementById("btnAddToDrill");
  const bootError = document.getElementById("bootError");
  const addModal = document.getElementById("addModal");
  const dropZone = document.getElementById("dropZone");
  const fileVideo = document.getElementById("fileVideo");
  const fileSrt = document.getElementById("fileSrt");
  const fileSrtZh = document.getElementById("fileSrtZh");
  const pickedVideo = document.getElementById("pickedVideo");
  const pickedSrt = document.getElementById("pickedSrt");
  const pickedSrtZh = document.getElementById("pickedSrtZh");
  const lessonTitleInput = document.getElementById("lessonTitle");
  const importMsg = document.getElementById("importMsg");
  const videoUrlInput = document.getElementById("videoUrl");
  const urlTitleInput = document.getElementById("urlTitle");
  const urlImportMsg = document.getElementById("urlImportMsg");
  const urlProgress = document.getElementById("urlProgress");
  const urlProgressMsg = document.getElementById("urlProgressMsg");
  const importUrlPanel = document.getElementById("importUrlPanel");
  const importLocalPanel = document.getElementById("importLocalPanel");
  const importReadingPanel = document.getElementById("importReadingPanel");
  const importFilesPanel = document.getElementById("importFilesPanel");
  const btnDoUrlImport = document.getElementById("btnDoUrlImport");
  const btnDoLocalImport = document.getElementById("btnDoLocalImport");
  const btnDoReadingImport = document.getElementById("btnDoReadingImport");
  const localDropZone = document.getElementById("localDropZone");
  const fileLocalVideo = document.getElementById("fileLocalVideo");
  const localFileMeta = document.getElementById("localFileMeta");
  const localFileName = document.getElementById("localFileName");
  const localFileDuration = document.getElementById("localFileDuration");
  const localFileSize = document.getElementById("localFileSize");
  const localTitleInput = document.getElementById("localTitle");
  const localImportMsg = document.getElementById("localImportMsg");
  const localProgress = document.getElementById("localProgress");
  const localProgressMsg = document.getElementById("localProgressMsg");
  const readingDropZone = document.getElementById("readingDropZone");
  const fileReading = document.getElementById("fileReading");
  const readingFileMeta = document.getElementById("readingFileMeta");
  const readingFileName = document.getElementById("readingFileName");
  const readingFileKind = document.getElementById("readingFileKind");
  const readingFileSize = document.getElementById("readingFileSize");
  const readingTitleInput = document.getElementById("readingTitle");
  const readingImportMsg = document.getElementById("readingImportMsg");
  const readingProgress = document.getElementById("readingProgress");
  const readingProgressMsg = document.getElementById("readingProgressMsg");
  const readingVoiceSelect = document.getElementById("readingVoice");
  const readingCategorySelect = document.getElementById("readingCategory");
  const urlCategorySelect = document.getElementById("urlCategory");
  const urlCookiesSelect = document.getElementById("urlCookies");
  const urlCookiesHint = document.getElementById("urlCookiesHint");
  const localCategorySelect = document.getElementById("localCategory");
  const localLanguageSelect = document.getElementById("localLanguage");
  const localLanguageHint = document.getElementById("localLanguageHint");
  const filesCategorySelect = document.getElementById("filesCategory");
  const categoryModal = document.getElementById("categoryModal");
  const categoryNameInput = document.getElementById("categoryNameInput");
  const categoryModalTitle = document.getElementById("categoryModalTitle");
  const categoryModalMsg = document.getElementById("categoryModalMsg");
  const btnSaveCategory = document.getElementById("btnSaveCategory");
  const workoutEditModal = document.getElementById("workoutEditModal");
  const workoutEditTitle = document.getElementById("workoutEditTitle");
  const workoutRenameFields = document.getElementById("workoutRenameFields");
  const workoutMoveFields = document.getElementById("workoutMoveFields");
  const editEnglishTitle = document.getElementById("editEnglishTitle");
  const editChineseTitle = document.getElementById("editChineseTitle");
  const editMoveCategory = document.getElementById("editMoveCategory");
  const workoutEditMsg = document.getElementById("workoutEditMsg");
  const btnSaveWorkoutEdit = document.getElementById("btnSaveWorkoutEdit");
  const categoryMenu = document.getElementById("categoryMenu");

  const videoEl = document.getElementById("video");
  const audioEl = document.getElementById("audio");
  /** Active media element (video or audio). */
  let video = videoEl;
  let lessonMediaKind = "video";
  const leftPane = document.getElementById("leftPane");
  const tvFrame = document.getElementById("tvFrame");
  const audioFrame = document.getElementById("audioFrame");
  const mediaColLabel = document.getElementById("mediaColLabel");
  const audioSeek = document.getElementById("audioSeek");
  const studyRows = document.getElementById("studyRows");
  const trainerTitle = document.getElementById("trainerTitle");
  const metaEl = document.getElementById("meta");
  const rangeInfo = document.getElementById("rangeInfo");
  const timeLabel = document.getElementById("timeLabel");
  const btnPlay = document.getElementById("btnPlay");
  const btnLoop = document.getElementById("btnLoop");
  const btnLoopMedia = document.getElementById("btnLoopMedia");
  const btnAbRepeat = document.getElementById("btnAbRepeat");
  const btnCC = document.getElementById("btnCC");
  const notesStatus = document.getElementById("notesStatus");
  const btnExportTranscript = document.getElementById("btnExportTranscript");
  const btnVisualMode = document.getElementById("btnVisualMode");
  const exportMenu = document.getElementById("exportMenu");
  const trimHint = document.getElementById("trimHint");
  const cueFormatToolbar = document.getElementById("cueFormatToolbar");
  const playerLayout = document.getElementById("playerLayout");
  const studyHead = document.getElementById("studyHead");
  const resizeVideo = document.getElementById("resizeVideo");
  const resizeStudy = document.getElementById("resizeStudy");
  let activeCueEdit = null;
  /** @type {Range | null} */
  let savedCueRange = null;
  let cueSaveTimer = null;
  let cuePointerDown = null;

  let currentLessonId = null;
  /** @type {string | null} */
  let currentDrillId = null;
  let drillMode = false;
  /** @type {Set<number>} */
  let drillPickIds = new Set();
  let opening = false;
  let pendingVideo = null;
  let pendingSrt = null;
  let pendingSrtZh = null;
  let urlPollTimer = null;
  let urlImportBusy = false;
  let activeUrlJobId = null;
  let localPollTimer = null;
  let localImportBusy = false;
  let activeLocalJobId = null;
  /** @type {{ path: string, name: string, size_mb?: number, duration_label?: string } | null} */
  let pendingLocal = null;
  let readingPollTimer = null;
  let readingImportBusy = false;
  let activeReadingJobId = null;
  /** @type {{ path: string, name: string, size_mb?: number, suffix?: string } | null} */
  let pendingReading = null;
  let lessonKind = "listening";
  /** @type {Array<{id:string,name:string,workout_count?:number,system?:boolean}>} */
  let categoriesCache = [];
  /** @type {string | null} */
  let currentCategoryId = null;
  let categoryModalMode = "create"; // create | rename
  let workoutEditMode = "rename"; // rename | move
  /** @type {string | null} */
  let workoutEditLessonId = null;

  let segments = [];
  let currentIndex = -1;
  /** @type {HTMLElement | null} */
  let activeWordEl = null;
  let activeWordSegIndex = -1;
  let activeWordIndex = -1;
  let looping = false;
  /** Loop entire video/audio from start when it ends. */
  let mediaLooping = false;
  /** A-B dictation repeat: null | number (seconds). */
  let abPointA = null;
  let abPointB = null;
  let abLooping = false;
  let padBefore = PAD_BEFORE0;
  let padAfter = PAD_AFTER0;
  let loopStart = 0;
  let loopEnd = 0;
  let ccOn = false;
  let textTrack = null;

  /** @type {Record<string, string>} segment_id -> note_html */
  let notesById = {};
  /** @type {Set<string>} */
  let dirtyNoteIds = new Set();
  let notesTimer = null;
  let notesSaving = false;
  let suppressNotesInput = false;
  /** @type {HTMLElement | null} */
  let activeNoteCell = null;

  /** @type {Record<string, string>} segment_id -> Chinese translation */
  let translationsById = {};
  let canUndoMerge = false;
  /** @type {Set<string>} session-only: which segment ids show Chinese */
  let zhVisibleIds = new Set();
  let translationApiAvailable = false;
  const btnGenAllZh = document.getElementById("btnGenAllZh");
  const btnUndoMerge = document.getElementById("btnUndoMerge");

  const INK_COLOR = "#4a3f35";
  const INK_DEBOUNCE_MS = 800;
  const INK_SIZES = { thin: 1.25, mid: 2.25, thick: 3.6 };
  const INK_MIN_DIST2 = 0.000036; // skip near-duplicate points (smoother, fewer kinks)
  const ERASER_R = 0.03; // normalized radius

  let handwriteMode = false;
  let inkTool = "pen"; // pen | eraser
  let inkSize = "mid"; // thin | mid | thick
  /** @type {Record<string, { width: number, height: number, strokes: any[] }>} */
  let handwritingById = {};
  /** @type {Set<string>} */
  let dirtyHandIds = new Set();
  let inkTimer = null;
  let inkSaving = false;
  let inkDrawing = false;
  /** @type {string | null} */
  let activeInkSid = null;
  /** @type {number | null} */
  let activeInkPointerId = null;
  /** @type {{ tool: string, color: string, size: string, points: number[][] } | null} */
  let currentStroke = null;

  const btnHandwrite = document.getElementById("btnHandwrite");
  const btnInkPen = document.getElementById("btnInkPen");
  const btnInkEraser = document.getElementById("btnInkEraser");
  const btnInkClear = document.getElementById("btnInkClear");
  const btnInkThin = document.getElementById("btnInkThin");
  const btnInkMid = document.getElementById("btnInkMid");
  const btnInkThick = document.getElementById("btnInkThick");
  const inkPointerHint = document.getElementById("inkPointerHint");
  const inkOnlyTools = () => document.querySelectorAll(".ink-only");
  const btnBoardWindow = document.getElementById("btnBoardWindow");
  const BOARD_CHANNEL = "listening-ripper-board";
  /** @type {Window | null} */
  let boardWindow = null;
  const boardChannel =
    typeof BroadcastChannel !== "undefined"
      ? new BroadcastChannel(BOARD_CHANNEL)
      : null;

  function currentBoardText() {
    if (currentIndex < 0 || !segments[currentIndex]) return "";
    return displayText(segments[currentIndex]);
  }

  function boardFocusPayload() {
    if (!currentLessonId || currentIndex < 0 || !segments[currentIndex]) return null;
    const seg = segments[currentIndex];
    return {
      type: "focus-segment",
      source: "main",
      lessonId: currentLessonId,
      segmentId: Number(seg.id),
      text: displayText(seg),
      ts: Date.now(),
    };
  }

  function postToBoard(msg) {
    const payload = { ...msg, source: "main", ts: Date.now() };
    try {
      boardChannel?.postMessage(payload);
    } catch (_) {
      /* ignore */
    }
    try {
      if (boardWindow && !boardWindow.closed) {
        boardWindow.postMessage({ channel: BOARD_CHANNEL, ...payload }, location.origin);
      }
    } catch (_) {
      /* ignore */
    }
  }

  function notifyBoardFocus() {
    const payload = boardFocusPayload();
    if (!payload) return;
    postToBoard(payload);
  }

  function openBoardWindow() {
    if (!currentLessonId) {
      setNotesStatus("请先打开一课");
      return;
    }
    if (currentIndex < 0 && segments.length) {
      selectSegment(0, { autoplay: false });
    }
    if (currentIndex < 0 || !segments[currentIndex]) {
      setNotesStatus("请先选择一句字幕");
      return;
    }
    const seg = segments[currentIndex];
    const url = `/board.html#lesson=${encodeURIComponent(currentLessonId)}&segment=${encodeURIComponent(
      String(seg.id)
    )}`;
    // Open synchronously on user click — avoids popup blockers
    let win = null;
    try {
      if (boardWindow && !boardWindow.closed) {
        boardWindow.focus();
        win = boardWindow;
        try {
          boardWindow.location.href = url;
        } catch (_) {
          /* cross-nav may fail; still notify */
        }
      } else {
        win = window.open(url, "lrHandwritingBoard", "width=1200,height=900");
        boardWindow = win;
      }
    } catch (err) {
      console.error(err);
      win = null;
    }
    if (!win) {
      setNotesStatus("无法打开大画板窗口（请允许弹窗）");
      return;
    }
    boardWindow = win;
    // Flush current ink, then push focus (board also reads hash)
    flushHandwritingNow().then(() => {
      notifyBoardFocus();
      setNotesStatus("大画板已打开 · 可拖到第二块屏幕");
      setTimeout(() => {
        if (notesStatus.textContent.startsWith("大画板已打开")) setNotesStatus("");
      }, 1800);
    });
  }

  async function applyBoardInkSaved(msg) {
    if (!currentLessonId || !msg) return;
    if (String(msg.lessonId) !== String(currentLessonId)) return;
    const sid = String(msg.segmentId);
    try {
      const res = await fetch(api("/handwriting"));
      if (!res.ok) return;
      const data = await res.json();
      const found = (data.pages || []).find((p) => p && String(p.segment_id) === sid);
      if (found) {
        handwritingById[sid] = {
          width: Number(found.width) || 1,
          height: Number(found.height) || 1,
          strokes: Array.isArray(found.strokes) ? found.strokes : [],
        };
      } else {
        handwritingById[sid] = emptyInkPage();
      }
      dirtyHandIds.delete(sid);
      syncInkCanvases();
    } catch (err) {
      console.error(err);
    }
  }

  function onBoardChannelMessage(msg) {
    if (!msg || msg.source === "main") return;
    if (msg.type === "request-state") {
      notifyBoardFocus();
      return;
    }
    if (msg.type === "ink-saved") {
      applyBoardInkSaved(msg);
    }
  }

  boardChannel?.addEventListener("message", (ev) => onBoardChannelMessage(ev.data));
  window.addEventListener("message", (ev) => {
    if (ev.origin !== location.origin) return;
    const data = ev.data;
    if (!data || data.channel !== BOARD_CHANNEL) return;
    onBoardChannelMessage(data);
  });

  function api(suffix = "") {
    return `/api/lessons/${encodeURIComponent(currentLessonId)}${suffix}`;
  }

  function fmt(t) {
    if (!Number.isFinite(t)) return "00:00.000";
    const m = Math.floor(t / 60);
    const s = t - m * 60;
    return `${String(m).padStart(2, "0")}:${s.toFixed(3).padStart(6, "0")}`;
  }

  function fmtShort(t) {
    if (!Number.isFinite(t)) return "00:00";
    const total = Math.max(0, Math.floor(t));
    const m = Math.floor(total / 60);
    const s = total % 60;
    return `${String(m).padStart(2, "0")}:${String(s).padStart(2, "0")}`;
  }

  /** Beginner-friendly time: 1分23.5秒 */
  function fmtLearner(t) {
    if (!Number.isFinite(t)) return "0秒";
    const sec = Math.max(0, t);
    const whole = Math.floor(sec);
    const tenths = Math.round((sec - whole) * 10);
    let m = Math.floor(whole / 60);
    let s = whole % 60;
    let d = tenths;
    if (d === 10) {
      d = 0;
      s += 1;
      if (s === 60) {
        s = 0;
        m += 1;
      }
    }
    if (m <= 0) {
      return d ? `${s}.${d}秒` : `${s}秒`;
    }
    return d ? `${m}分${s}.${d}秒` : `${m}分${s}秒`;
  }

  function clamp(n, lo, hi) {
    return Math.max(lo, Math.min(hi, n));
  }

  function duration() {
    const d = video.duration;
    return Number.isFinite(d) && d > 0 ? d : Infinity;
  }

  function computeRange(seg) {
    const start = clamp(seg.start - padBefore, 0, duration());
    let end = clamp(seg.end + padAfter, 0, duration());
    if (end <= start) end = Math.min(duration(), start + 0.2);
    return { start, end };
  }

  function showTrimHint(msg) {
    if (!trimHint) return;
    trimHint.hidden = !msg;
    trimHint.textContent = msg || "";
    if (msg) {
      clearTimeout(showTrimHint._t);
      showTrimHint._t = setTimeout(() => {
        trimHint.hidden = true;
        trimHint.textContent = "";
      }, 1800);
    }
  }

  function tryAdjustPad(deltaBefore, deltaAfter) {
    if (currentIndex < 0 || !segments[currentIndex]) {
      showTrimHint("请先选择一句字幕");
      return false;
    }
    const seg = segments[currentIndex];
    const nextBefore = padBefore + deltaBefore;
    const nextAfter = padAfter + deltaAfter;
    const start = clamp(seg.start - nextBefore, 0, duration());
    const end = clamp(seg.end + nextAfter, 0, duration());
    if (start >= end - 0.05) {
      showTrimHint("时间太短了，这句不能再剪");
      return false;
    }
    padBefore = nextBefore;
    padAfter = nextAfter;
    applyLoopWindow();
    return true;
  }

  function htmlToPlain(html) {
    const d = document.createElement("div");
    d.innerHTML = html || "";
    return (d.innerText || d.textContent || "").replace(/\u00a0/g, " ").replace(/\s+\n/g, "\n").trim();
  }

  function escapeHtml(text) {
    return String(text || "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function setCueDisplay(textEl, seg) {
    if (!textEl) return;
    if (seg.edited_html && String(seg.edited_html).trim()) {
      textEl.innerHTML = seg.edited_html;
    } else {
      textEl.textContent = displayText(seg);
    }
    decorateCueWords(textEl, seg);
  }

  /** Unwrap previous karaoke spans without losing rich-text marks. */
  function unwrapWordSpans(root) {
    if (!root) return;
    root.querySelectorAll("span.word").forEach((span) => {
      const parent = span.parentNode;
      if (!parent) return;
      while (span.firstChild) parent.insertBefore(span.firstChild, span);
      parent.removeChild(span);
      parent.normalize();
    });
  }

  /**
   * Wrap each visible English word in <span class="word"> while keeping
   * strong / red / blue / underline marks. Timing comes from seg.words.
   */
  function decorateCueWords(textEl, seg) {
    if (!textEl || !seg) return;
    unwrapWordSpans(textEl);
    const words = Array.isArray(seg.words) ? seg.words : [];
    const source = seg.word_timing_source || "";
    if (!words.length || source === "unavailable" || source === "none") {
      textEl.removeAttribute("data-word-timing");
      return;
    }
    textEl.dataset.wordTiming = source === "estimated" ? "estimated" : "whisper";

    const walker = document.createTreeWalker(textEl, NodeFilter.SHOW_TEXT, null);
    const textNodes = [];
    while (walker.nextNode()) textNodes.push(walker.currentNode);

    let wordIdx = 0;
    const wordRe = /\S+/g;

    for (const node of textNodes) {
      if (wordIdx >= words.length) break;
      const text = node.nodeValue || "";
      if (!text || !/\S/.test(text)) continue;

      wordRe.lastIndex = 0;
      const parts = [];
      let last = 0;
      let m;
      while ((m = wordRe.exec(text)) !== null) {
        if (wordIdx >= words.length) {
          parts.push(document.createTextNode(text.slice(m.index)));
          last = text.length;
          break;
        }
        if (m.index > last) {
          parts.push(document.createTextNode(text.slice(last, m.index)));
        }
        const span = document.createElement("span");
        span.className = "word";
        span.dataset.wordIndex = String(wordIdx);
        const w = words[wordIdx];
        if (w && w.start != null) span.dataset.wordStart = String(w.start);
        if (w && w.end != null) span.dataset.wordEnd = String(w.end);
        span.textContent = m[0];
        parts.push(span);
        wordIdx += 1;
        last = m.index + m[0].length;
      }
      if (last < text.length) {
        parts.push(document.createTextNode(text.slice(last)));
      }
      if (parts.length === 1 && parts[0] === node) continue;
      const parent = node.parentNode;
      if (!parent) continue;
      for (const p of parts) parent.insertBefore(p, node);
      parent.removeChild(node);
    }
  }

  function clearActiveWord() {
    if (activeWordEl) {
      activeWordEl.classList.remove("word-active");
      activeWordEl = null;
    }
    activeWordSegIndex = -1;
    activeWordIndex = -1;
  }

  function findWordIndexAtTime(words, t) {
    if (!words || !words.length) return -1;
    // Prefer word whose [start, end) contains t; else last word that started.
    let lastStarted = -1;
    for (let i = 0; i < words.length; i++) {
      const ws = Number(words[i].start);
      let we = Number(words[i].end);
      if (!(Number.isFinite(ws) && Number.isFinite(we))) continue;
      // Whisper sometimes emits zero-width tokens; give a tiny audible window.
      if (we <= ws) we = ws + 0.08;
      if (t >= ws && t < we) return i;
      if (t >= ws) lastStarted = i;
    }
    if (lastStarted >= 0) {
      const last = words[lastStarted];
      let we = Number(last.end);
      const ws = Number(last.start);
      if (we <= ws) we = ws + 0.08;
      if (Number.isFinite(we) && t < we + 0.35) return lastStarted;
    }
    return -1;
  }

  function updateActiveWord(t) {
    if (!segments.length || currentIndex < 0) {
      clearActiveWord();
      return;
    }
    const time = Number(t);
    if (!Number.isFinite(time)) return;

    let segIndex = currentIndex;
    if (!looping) {
      const at = indexAtTime(time);
      if (at >= 0) segIndex = at;
    }
    const seg = segments[segIndex];
    if (!seg) {
      clearActiveWord();
      return;
    }
    const words = Array.isArray(seg.words) ? seg.words : [];
    const source = seg.word_timing_source || "";
    if (!words.length || source === "unavailable" || source === "none") {
      clearActiveWord();
      return;
    }

    const wi = findWordIndexAtTime(words, time);
    if (wi < 0) {
      clearActiveWord();
      return;
    }
    if (wi === activeWordIndex && segIndex === activeWordSegIndex) return;

    if (activeWordEl) activeWordEl.classList.remove("word-active");

    const row = studyRows.querySelector(`.study-row[data-index="${segIndex}"]`);
    const next =
      row?.querySelector?.(`.cue-text span.word[data-word-index="${wi}"]`) || null;
    if (next) {
      next.classList.add("word-active");
      activeWordEl = next;
      activeWordSegIndex = segIndex;
      activeWordIndex = wi;
    } else {
      activeWordEl = null;
      activeWordSegIndex = segIndex;
      activeWordIndex = wi;
    }
  }

  function stemsMatch(a, b) {
    const norm = (name) =>
      String(name)
        .replace(/\.[^.]+$/, "")
        .toLowerCase()
        .replace(/\s*\(transcribed on .+\)\s*$/i, "")
        .replace(/\s*\[[^\]]+\]\s*$/g, "")
        .replace(/[^a-z0-9]+/g, "");
    const na = norm(a);
    const nb = norm(b);
    if (!na || !nb) return false;
    return na === nb || na.startsWith(nb) || nb.startsWith(na);
  }

  function titleFromFilename(name) {
    return String(name)
      .replace(/\.[^.]+$/, "")
      .replace(/\s*\(transcribed on .+\)\s*$/i, "")
      .replace(/\s*\[[^\]]+\]\s*$/g, "")
      .replace(/[_-]+/g, " ")
      .replace(/\s+/g, " ")
      .trim();
  }

  function parseLessonHash() {
    const raw = location.hash.replace(/^#/, "");
    if (!raw) return { lesson: null, category: null, drill: null };
    const params = new URLSearchParams(raw.includes("=") ? raw : `lesson=${raw}`);
    const lesson = params.get("lesson");
    const category = params.get("category");
    const drill = params.get("drill");
    return {
      lesson: lesson ? decodeURIComponent(lesson) : null,
      category: category ? decodeURIComponent(category) : null,
      drill: drill ? decodeURIComponent(drill) : null,
    };
  }

  function setHash(lessonId) {
    const next = `#lesson=${encodeURIComponent(lessonId)}`;
    if (location.hash !== next) history.replaceState(null, "", next);
  }

  function setDrillHash(drillId) {
    const next = `#drill=${encodeURIComponent(drillId)}`;
    if (location.hash !== next) history.replaceState(null, "", next);
  }

  function setCategoryHash(categoryId) {
    const next = `#category=${encodeURIComponent(categoryId)}`;
    if (location.hash !== next) history.replaceState(null, "", next);
  }

  function clearHash() {
    if (location.hash) history.replaceState(null, "", location.pathname + location.search);
  }

  function displayLessonTitle(meta) {
    const en = (meta.english_title || "").trim();
    const zh = (meta.chinese_title || "").trim();
    if (en) return en;
    if (zh) return zh;
    return meta.title || meta.lesson_id || "Untitled";
  }

  function closeAllMenus() {
    document.querySelectorAll(".menu-pop").forEach((el) => {
      el.hidden = true;
    });
  }

  function setNotesStatus(text) {
    notesStatus.textContent = text || "";
  }

  function isNoteEmptyHtml(html) {
    const text = String(html || "")
      .replace(/<br\s*\/?>/gi, "")
      .replace(/&nbsp;/gi, " ")
      .replace(/<[^>]+>/g, "")
      .trim();
    return !text;
  }

  function syncNoteEmptyClass(el) {
    el.classList.toggle("is-empty", isNoteEmptyHtml(el.innerHTML));
  }

  function setLessonMediaKind(kind) {
    const nextKind = kind === "audio" ? "audio" : "video";
    const next = nextKind === "audio" ? audioEl : videoEl;
    if (video !== next) {
      try {
        video.pause();
        video.removeAttribute("src");
        video.load();
      } catch (_) {}
      video = next;
    }
    lessonMediaKind = nextKind;
    if (leftPane) leftPane.classList.toggle("is-audio", nextKind === "audio");
    if (tvFrame) tvFrame.hidden = nextKind === "audio";
    if (audioFrame) audioFrame.hidden = nextKind !== "audio";
    if (mediaColLabel) {
      const en = mediaColLabel.querySelector(".btn-en");
      const zh = mediaColLabel.querySelector(".btn-zh");
      if (en) en.textContent = nextKind === "audio" ? "Audio" : "Video";
      if (zh) zh.textContent = nextKind === "audio" ? "音频" : "视频";
    }
    if (btnCC) btnCC.hidden = nextKind === "audio";
    applyMediaLoop();
  }

  function applyReadingLabels(isReading) {
    lessonKind = isReading ? "reading" : "listening";
    const cueLabel = studyHead?.querySelector(".cue-col-label");
    if (cueLabel) {
      const spans = cueLabel.querySelectorAll(":scope > span");
      if (spans[0]) spans[0].textContent = isReading ? "Reading" : "Transcript";
      if (spans[1]) spans[1].textContent = isReading ? "阅读原文" : "字幕";
    }
    const prev = document.getElementById("btnPrev");
    const next = document.getElementById("btnNext");
    if (prev) {
      const en = prev.querySelector(".btn-en");
      const zh = prev.querySelector(".btn-zh");
      if (en) en.textContent = "Previous";
      if (zh) zh.textContent = isReading ? "上一段" : "上一句";
    }
    if (next) {
      const en = next.querySelector(".btn-en");
      const zh = next.querySelector(".btn-zh");
      if (en) en.textContent = "Next";
      if (zh) zh.textContent = isReading ? "下一段" : "下一句";
    }
    metaEl && metaEl.classList.toggle("is-reading", !!isReading);
  }

  function applyMediaLoop() {
    try {
      // Drill packs: never natively loop the whole source media file.
      const nativeLoop = !!mediaLooping && !drillMode;
      if (videoEl) videoEl.loop = nativeLoop;
      if (audioEl) audioEl.loop = nativeLoop;
    } catch (_) {}
  }

  function updateLoopMediaButton() {
    if (!btnLoopMedia) return;
    btnLoopMedia.setAttribute("aria-pressed", mediaLooping ? "true" : "false");
    const en = btnLoopMedia.querySelector(".btn-en");
    const zh = btnLoopMedia.querySelector(".btn-zh");
    if (drillMode) {
      if (en) en.textContent = mediaLooping ? "Pack Loop On" : "Pack Loop";
      if (zh) zh.textContent = mediaLooping ? "包内循环开" : "包内循环";
    } else {
      if (en) en.textContent = mediaLooping ? "Media Loop On" : "Media Loop";
      if (zh) zh.textContent = mediaLooping ? "整段循环开" : "整段循环";
    }
    btnLoopMedia.classList.toggle("active", mediaLooping);
    applyMediaLoop();
  }

  function syncAudioSeek() {
    if (lessonMediaKind !== "audio" || !audioSeek || !video) return;
    const dur = Number.isFinite(video.duration) && video.duration > 0 ? video.duration : 0;
    if (!dur) {
      audioSeek.value = "0";
      return;
    }
    audioSeek.value = String(Math.round((video.currentTime / dur) * 1000));
  }

  // ---------- Library ----------

  function showLibrary(errorText = "") {
    flushNotesNow();
    currentLessonId = null;
    currentDrillId = null;
    drillMode = false;
    drillPickIds = new Set();
    opening = false;
    libraryView.hidden = false;
    trainerView.hidden = true;
    try {
      video.pause();
      video.removeAttribute("src");
      video.load();
    } catch (_) {}
    setLessonMediaKind("video");
    applyReadingLabels(false);
    bootError.hidden = !errorText;
    bootError.textContent = errorText || "";
    setNotesStatus("");
    activeNoteCell = null;
    const hash = parseLessonHash();
    if (hash.category) {
      openCategory(hash.category, { skipHash: true });
    } else {
      showCategoriesHome();
    }
  }

  function showCategoriesHome() {
    currentCategoryId = null;
    clearHash();
    categoriesHome.hidden = false;
    categoryDetail.hidden = true;
    closeAllMenus();
    refreshCategories();
    refreshDrills();
  }

  async function refreshDrills() {
    if (!drillList) return;
    try {
      const res = await fetch("/api/drills");
      if (!res.ok) throw new Error("Failed to load drills");
      const data = await res.json();
      const packs = data.drills || [];
      drillList.innerHTML = "";
      if (drillEmpty) drillEmpty.hidden = packs.length > 0;
      packs.forEach((pack) => {
        const btn = document.createElement("button");
        btn.type = "button";
        btn.className = "drill-row";
        const n = pack.item_count || 0;
        const src = (pack.sources || []).slice(0, 2).join(" · ");
        const cat = categoriesCache.find((c) => c.id === pack.category_id);
        const catLabel = cat ? cat.name : "";
        btn.innerHTML = `
          <div>
            <p class="title"></p>
            <p class="meta"></p>
          </div>
          <span class="count"></span>`;
        btn.querySelector(".title").textContent = pack.title || pack.id;
        const metaBits = [];
        if (catLabel) metaBits.push(catLabel);
        if (src) metaBits.push(src);
        if (!metaBits.length) metaBits.push("空包 · 打开课程勾选句子加入");
        btn.querySelector(".meta").textContent = metaBits.join(" · ");
        btn.querySelector(".count").textContent = n === 1 ? "1 句" : `${n} 句`;
        btn.addEventListener("click", () => openDrill(pack.id));
        btn.addEventListener("contextmenu", (e) => {
          e.preventDefault();
          if (confirm(`删除「${pack.title}」？`)) {
            fetch(`/api/drills/${encodeURIComponent(pack.id)}`, { method: "DELETE" })
              .then(() => refreshDrills())
              .catch(() => {});
          }
        });
        drillList.appendChild(btn);
      });
    } catch (err) {
      console.error(err);
      if (drillEmpty) {
        drillEmpty.hidden = false;
        drillEmpty.textContent = "无法加载精听精练列表";
      }
    }
  }

  function syncDrillPickUi() {
    if (!btnAddToDrill) return;
    const n = drillPickIds.size;
    const show = !drillMode && n > 0;
    btnAddToDrill.hidden = !show;
    btnAddToDrill.textContent = n ? `加入精听精练 (${n})` : "加入精听精练";
    studyRows?.querySelectorAll?.(".study-row")?.forEach((row) => {
      const sid = Number(row.dataset.segmentId);
      row.classList.toggle("drill-picked", drillPickIds.has(sid));
      const cb = row.querySelector(".drill-pick-cb");
      if (cb) cb.checked = drillPickIds.has(sid);
    });
  }

  function toggleDrillPick(segmentId, { force } = {}) {
    if (drillMode) return;
    const sid = Number(segmentId);
    if (!Number.isFinite(sid)) return;
    if (force === true) drillPickIds.add(sid);
    else if (force === false) drillPickIds.delete(sid);
    else if (drillPickIds.has(sid)) drillPickIds.delete(sid);
    else drillPickIds.add(sid);
    syncDrillPickUi();
  }

  function closeDrillModal() {
    if (drillModal) drillModal.hidden = true;
    if (drillModalMsg) drillModalMsg.hidden = true;
  }

  async function openDrillAddModal() {
    if (drillMode || !drillPickIds.size || !currentLessonId) return;
    const packsRes = await fetch("/api/drills");
    const packs = packsRes.ok ? ((await packsRes.json()).drills || []) : [];
    if (!drillPackSelect) return;
    drillPackSelect.innerHTML = "";
    const optNew = document.createElement("option");
    optNew.value = "__new__";
    optNew.textContent = "＋ 新建精听精练（自动编号）";
    drillPackSelect.appendChild(optNew);
    packs.forEach((p) => {
      const opt = document.createElement("option");
      opt.value = p.id;
      opt.textContent = `${p.title}（${p.item_count || 0} 句）`;
      drillPackSelect.appendChild(opt);
    });
    // Prefer latest pack if any
    if (packs.length) {
      drillPackSelect.value = packs[packs.length - 1].id;
    }
    const nums = [...drillPickIds].sort((a, b) => a - b);
    const labels = nums
      .map((id) => {
        const seg = segments.find((s) => Number(s.id) === id);
        return seg ? `第 ${displaySegNum(seg, segments.indexOf(seg))} 句` : `seg ${id}`;
      })
      .join("、");
    if (drillModalSummary) {
      drillModalSummary.textContent = `将把 ${labels} 加入选定的精听精练包。`;
    }
    if (drillModalMsg) drillModalMsg.hidden = true;
    if (drillModal) drillModal.hidden = false;
  }

  async function confirmDrillAdd() {
    if (!currentLessonId || !drillPickIds.size) return;
    const choice = drillPackSelect?.value || "__new__";
    const ids = [...drillPickIds];
    try {
      if (drillModalMsg) {
        drillModalMsg.hidden = false;
        drillModalMsg.textContent = "正在加入…";
      }
      let packId = choice;
      if (choice === "__new__") {
        const res = await fetch("/api/drills", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            lesson_id: currentLessonId,
            segment_ids: ids,
          }),
        });
        const data = await res.json();
        if (!res.ok || !data.ok) throw new Error(data.error || "创建失败");
        packId = data.drill?.id;
        setNotesStatus(`已加入 ${data.drill?.title || "精听精练"}（${data.added || ids.length} 句）`);
      } else {
        const res = await fetch(`/api/drills/${encodeURIComponent(packId)}/items`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            lesson_id: currentLessonId,
            segment_ids: ids,
          }),
        });
        const data = await res.json();
        if (!res.ok || !data.ok) throw new Error(data.error || "加入失败");
        setNotesStatus(`已加入 ${data.drill?.title || "精听精练"}（+${data.added || 0}）`);
      }
      drillPickIds = new Set();
      syncDrillPickUi();
      closeDrillModal();
      refreshDrills();
    } catch (err) {
      if (drillModalMsg) {
        drillModalMsg.hidden = false;
        drillModalMsg.textContent = String(err.message || err);
      }
    }
  }

  async function switchDrillMedia(lessonId, kind) {
    if (!lessonId || lessonId === currentLessonId) return;
    currentLessonId = lessonId;
    setLessonMediaKind(kind === "audio" ? "audio" : "video");
    video.pause();
    video.src = `/api/lessons/${encodeURIComponent(lessonId)}/video`;
    video.load();
    await new Promise((resolve) => {
      const done = () => resolve();
      video.addEventListener("loadedmetadata", done, { once: true });
      setTimeout(done, 2500);
    });
    updateTimeLabel();
    syncAudioSeek();
  }

  async function openDrill(drillId) {
    if (!drillId) return;
    if (opening && currentDrillId === drillId && drillMode) return;
    await flushNotesNow();
    opening = true;
    drillMode = true;
    currentDrillId = drillId;
    drillPickIds = new Set();
    setDrillHash(drillId);
    bootError.hidden = true;
    try {
      const res = await fetch(`/api/drills/${encodeURIComponent(drillId)}`);
      if (res.status === 404) {
        showLibrary("精听精练不存在");
        return;
      }
      if (!res.ok) throw new Error("加载精听精练失败");
      const data = await res.json();
      const pack = data.drill || {};
      segments = data.segments || [];
      rememberWhisperWords(segments);
      canUndoMerge = false;
      currentIndex = -1;
      looping = true;
      mediaLooping = false;
      clearAbRepeat();
      padBefore = PAD_BEFORE0;
      padAfter = PAD_AFTER0;
      ccOn = false;
      textTrack = null;
      activeNoteCell = null;
      dirtyNoteIds = new Set();
      notesById = {};
      handwritingById = {};
      dirtyHandIds = new Set();
      translationsById = {};
      zhVisibleIds = new Set();
      setHandwriteMode(false);
      updateLoopButton();
      updateLoopMediaButton();
      updateCCButton();
      setNotesStatus("");
      updateGenAllZhButton();
      syncUndoMergeButton();
      syncDrillPickUi();

      libraryView.hidden = true;
      trainerView.hidden = false;

      const title = pack.title || "精听精练";
      trainerTitle.textContent = title;
      metaEl.textContent = `${segments.length} 句复习`;
      document.title = `${title} · Listening Ripper X`;

      const primaryId = data.primary_lesson_id || segments[0]?.lesson_id;
      currentLessonId = primaryId || null;
      const kind = data.primary_media_kind || segments[0]?.media_kind || "audio";
      setLessonMediaKind(kind === "audio" ? "audio" : "video");
      applyReadingLabels(false);
      video.pause();
      if (primaryId) {
        video.src = `/api/lessons/${encodeURIComponent(primaryId)}/video`;
        video.load();
      }

      renderStudyRows();
      updateRangeInfo();
      const onMeta = () => {
        updateTimeLabel();
        syncAudioSeek();
      };
      if (video.readyState >= 1) onMeta();
      else video.addEventListener("loadedmetadata", onMeta, { once: true });
    } catch (err) {
      console.error(err);
      showLibrary(String(err.message || err));
    } finally {
      opening = false;
    }
  }

  async function refreshCategories() {
    const res = await fetch("/api/categories");
    if (!res.ok) throw new Error("Failed to load categories");
    const data = await res.json();
    categoriesCache = data.categories || [];
    categoryList.innerHTML = "";
    libraryEmpty.hidden = categoriesCache.length > 0;
    categoriesCache.forEach((cat) => {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "category-row";
      const count = cat.workout_count || 0;
      btn.innerHTML = `
        <p class="title"></p>
        <span class="count"></span>`;
      btn.querySelector(".title").textContent = cat.name;
      btn.querySelector(".count").textContent =
        count === 1 ? "1 workout" : `${count} workouts`;
      btn.addEventListener("click", () => openCategory(cat.id));
      categoryList.appendChild(btn);
    });
    fillCategorySelects();
  }

  function fillCategorySelects(selectedId) {
    const preferred =
      selectedId ||
      currentCategoryId ||
      (categoriesCache.find((c) => c.id === "english") || categoriesCache[0] || {}).id;
    [urlCategorySelect, localCategorySelect, readingCategorySelect, filesCategorySelect, editMoveCategory].forEach(
      (sel) => {
        if (!sel) return;
        const keep = sel.value;
        sel.innerHTML = "";
        categoriesCache.forEach((cat) => {
          const opt = document.createElement("option");
          opt.value = cat.id;
          opt.textContent = cat.name;
          sel.appendChild(opt);
        });
        const want = keep || preferred;
        if (want && [...sel.options].some((o) => o.value === want)) {
          sel.value = want;
        }
      }
    );
  }

  async function openCategory(categoryId, { skipHash = false } = {}) {
    currentCategoryId = categoryId;
    if (!skipHash) setCategoryHash(categoryId);
    categoriesHome.hidden = true;
    categoryDetail.hidden = false;
    closeAllMenus();
    if (!categoriesCache.length) {
      await refreshCategories();
    }
    const cat = categoriesCache.find((c) => c.id === categoryId);
    categoryDetailTitle.textContent = cat ? cat.name : categoryId;
    const menuBtn = document.getElementById("btnCategoryMenu");
    if (menuBtn) {
      menuBtn.hidden = !!(cat && cat.id === "uncategorized" && cat.system);
      // Still allow rename for Uncategorized; hide only delete via menu handler
      menuBtn.hidden = false;
    }
    await refreshCategoryWorkouts();
  }

  async function refreshCategoryWorkouts() {
    if (!currentCategoryId) return;
    const [lessonsRes, drillsRes] = await Promise.all([
      fetch(`/api/lessons?category_id=${encodeURIComponent(currentCategoryId)}`),
      fetch(`/api/drills?category_id=${encodeURIComponent(currentCategoryId)}`),
    ]);
    if (!lessonsRes.ok) throw new Error("Failed to load workouts");
    const data = await lessonsRes.json();
    const lessons = data.lessons || [];
    const drills = drillsRes.ok ? ((await drillsRes.json()).drills || []) : [];
    lessonList.innerHTML = "";
    categoryEmpty.hidden = lessons.length > 0 || drills.length > 0;
    if (categoryEmpty && !lessons.length && !drills.length) {
      categoryEmpty.textContent = "No workouts in this category yet.";
    }
    drills.forEach((pack) => {
      lessonList.appendChild(buildDrillRow(pack));
    });
    lessons.forEach((lesson) => {
      lessonList.appendChild(buildLessonRow(lesson));
    });
  }

  function buildDrillRow(pack) {
    const row = document.createElement("div");
    row.className = "lesson-row drill-in-category";
    const n = pack.item_count || 0;
    const src = (pack.sources || []).slice(0, 2).join(" · ");
    row.innerHTML = `
      <div class="lesson-main">
        <p class="title"></p>
        <p class="title-zh" hidden></p>
        <p class="meta-line"></p>
      </div>
      <div class="dur"></div>
      <div class="menu-wrap">
        <button type="button" class="btn btn-text menu-trigger" aria-label="Drill menu">⋯</button>
        <div class="menu-pop" hidden>
          <button type="button" data-action="move">Move</button>
          <button type="button" data-action="delete" class="danger">Delete</button>
        </div>
      </div>`;
    row.querySelector(".title").textContent = pack.title || pack.id;
    row.querySelector(".meta-line").textContent =
      (src ? `${src} · ` : "") + (n === 1 ? "1 句 · 精听精练" : `${n} 句 · 精听精练`);
    row.querySelector(".dur").textContent = "精练";
    row.querySelector(".lesson-main").addEventListener("click", () => openDrill(pack.id));
    const menu = row.querySelector(".menu-pop");
    const trigger = row.querySelector(".menu-trigger");
    trigger.addEventListener("click", (e) => {
      e.stopPropagation();
      const open = !menu.hidden;
      closeAllMenus();
      menu.hidden = open;
    });
    menu.addEventListener("click", (e) => e.stopPropagation());
    menu.querySelector('[data-action="move"]').addEventListener("click", () => {
      closeAllMenus();
      openDrillMove(pack);
    });
    menu.querySelector('[data-action="delete"]').addEventListener("click", async () => {
      closeAllMenus();
      if (!confirm(`删除「${pack.title || pack.id}」？`)) return;
      const res = await fetch(`/api/drills/${encodeURIComponent(pack.id)}`, { method: "DELETE" });
      const data = await res.json().catch(() => ({}));
      if (!res.ok || data.ok === false) {
        alert(data.error || "Delete failed");
        return;
      }
      await refreshCategoryWorkouts();
      await refreshDrills();
      await refreshCategories();
    });
    return row;
  }

  function openDrillMove(pack) {
    workoutEditMode = "move-drill";
    workoutEditLessonId = pack.id;
    workoutEditTitle.textContent = "Move 精听精练";
    btnSaveWorkoutEdit.textContent = "Move";
    workoutRenameFields.hidden = true;
    workoutMoveFields.hidden = false;
    fillCategorySelects(pack.category_id);
    editMoveCategory.value = pack.category_id || currentCategoryId || "";
    workoutEditMsg.hidden = true;
    workoutEditModal.hidden = false;
  }

  function buildLessonRow(lesson) {
    const row = document.createElement("div");
    row.className = "lesson-row";
    row.innerHTML = `
      <div class="lesson-main">
        <p class="title"></p>
        <p class="title-zh" hidden></p>
        <p class="meta-line"></p>
      </div>
      <div class="dur"></div>
      <div class="menu-wrap">
        <button type="button" class="btn btn-text menu-trigger" aria-label="Workout menu">⋯</button>
        <div class="menu-pop" hidden>
          <button type="button" data-action="rename">Rename</button>
          <button type="button" data-action="move">Move</button>
          <button type="button" data-action="delete" class="danger">Delete</button>
        </div>
      </div>`;
    const en = (lesson.english_title || "").trim();
    const zh = (lesson.chinese_title || "").trim();
    const titleEl = row.querySelector(".title");
    const zhEl = row.querySelector(".title-zh");
    if (en && zh) {
      titleEl.textContent = en;
      zhEl.hidden = false;
      zhEl.textContent = zh;
    } else {
      titleEl.textContent = en || zh || lesson.title || lesson.lesson_id;
      zhEl.hidden = true;
    }
    const bits = [];
    if (lesson.duration_label && lesson.duration_label !== "—") bits.push(lesson.duration_label);
    if (lesson.added_label) bits.push(lesson.added_label);
    row.querySelector(".meta-line").textContent = bits.join(" · ");
    row.querySelector(".dur").textContent = "";

    row.querySelector(".lesson-main").addEventListener("click", () => {
      openLesson(lesson.lesson_id);
    });

    const menu = row.querySelector(".menu-pop");
    const trigger = row.querySelector(".menu-trigger");
    trigger.addEventListener("click", (e) => {
      e.stopPropagation();
      const open = !menu.hidden;
      closeAllMenus();
      menu.hidden = open;
    });
    menu.addEventListener("click", (e) => e.stopPropagation());
    menu.querySelector('[data-action="rename"]').addEventListener("click", () => {
      closeAllMenus();
      openWorkoutRename(lesson);
    });
    menu.querySelector('[data-action="move"]').addEventListener("click", () => {
      closeAllMenus();
      openWorkoutMove(lesson);
    });
    menu.querySelector('[data-action="delete"]').addEventListener("click", async () => {
      closeAllMenus();
      const label = displayLessonTitle(lesson);
      if (!confirm(`Delete workout “${label}”?\n\nVideo files you imported locally will not be deleted from disk.`)) {
        return;
      }
      const res = await fetch(`/api/lessons/${encodeURIComponent(lesson.lesson_id)}`, {
        method: "DELETE",
      });
      const data = await res.json().catch(() => ({}));
      if (!res.ok || data.ok === false) {
        alert(data.error || "Delete failed");
        return;
      }
      await refreshCategoryWorkouts();
      await refreshCategories();
    });
    return row;
  }

  function openCategoryModal(mode) {
    categoryModalMode = mode;
    categoryModalMsg.hidden = true;
    if (mode === "create") {
      categoryModalTitle.textContent = "New Category";
      btnSaveCategory.textContent = "Create";
      categoryNameInput.value = "";
    } else {
      categoryModalTitle.textContent = "Rename Category";
      btnSaveCategory.textContent = "Save";
      const cat = categoriesCache.find((c) => c.id === currentCategoryId);
      categoryNameInput.value = cat ? cat.name : "";
    }
    categoryModal.hidden = false;
    categoryNameInput.focus();
  }

  function closeCategoryModal() {
    categoryModal.hidden = true;
  }

  async function saveCategoryModal() {
    categoryModalMsg.hidden = true;
    const name = categoryNameInput.value.trim();
    if (!name) {
      categoryModalMsg.hidden = false;
      categoryModalMsg.textContent = "Please enter a name";
      return;
    }
    try {
      if (categoryModalMode === "create") {
        const res = await fetch("/api/categories", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ name }),
        });
        const data = await res.json();
        if (!data.ok) throw new Error(data.error || "Create failed");
        closeCategoryModal();
        await refreshCategories();
        openCategory(data.category.id);
      } else {
        const res = await fetch(`/api/categories/${encodeURIComponent(currentCategoryId)}`, {
          method: "PATCH",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ name }),
        });
        const data = await res.json();
        if (!data.ok) throw new Error(data.error || "Rename failed");
        closeCategoryModal();
        await refreshCategories();
        categoryDetailTitle.textContent = data.category.name;
      }
    } catch (err) {
      categoryModalMsg.hidden = false;
      categoryModalMsg.textContent = String(err.message || err);
    }
  }

  async function deleteCurrentCategory() {
    const cat = categoriesCache.find((c) => c.id === currentCategoryId);
    if (!cat) return;
    if (cat.id === "uncategorized") {
      alert("Cannot delete Uncategorized.");
      return;
    }
    if (
      !confirm(
        `Delete this category?\n\n“${cat.name}”\n\nWorkouts will move to Uncategorized.`
      )
    ) {
      return;
    }
    const res = await fetch(`/api/categories/${encodeURIComponent(cat.id)}`, {
      method: "DELETE",
    });
    const data = await res.json().catch(() => ({}));
    if (!res.ok || data.ok === false) {
      alert(data.error || "Delete failed");
      return;
    }
    showCategoriesHome();
  }

  function openWorkoutRename(lesson) {
    workoutEditMode = "rename";
    workoutEditLessonId = lesson.lesson_id;
    workoutEditTitle.textContent = "Rename Workout";
    btnSaveWorkoutEdit.textContent = "Save";
    workoutRenameFields.hidden = false;
    workoutMoveFields.hidden = true;
    editEnglishTitle.value = lesson.english_title || "";
    editChineseTitle.value = lesson.chinese_title || "";
    workoutEditMsg.hidden = true;
    workoutEditModal.hidden = false;
    editEnglishTitle.focus();
  }

  function openWorkoutMove(lesson) {
    workoutEditMode = "move";
    workoutEditLessonId = lesson.lesson_id;
    workoutEditTitle.textContent = "Move Workout";
    btnSaveWorkoutEdit.textContent = "Move";
    workoutRenameFields.hidden = true;
    workoutMoveFields.hidden = false;
    fillCategorySelects(lesson.category_id);
    editMoveCategory.value = lesson.category_id || currentCategoryId;
    workoutEditMsg.hidden = true;
    workoutEditModal.hidden = false;
  }

  function closeWorkoutEdit() {
    workoutEditModal.hidden = true;
    workoutEditLessonId = null;
  }

  async function saveWorkoutEdit() {
    if (!workoutEditLessonId) return;
    workoutEditMsg.hidden = true;
    try {
      let body;
      let url;
      if (workoutEditMode === "move-drill") {
        body = { category_id: editMoveCategory.value || null };
        url = `/api/drills/${encodeURIComponent(workoutEditLessonId)}`;
      } else if (workoutEditMode === "rename") {
        const en = editEnglishTitle.value.trim();
        const zh = editChineseTitle.value.trim();
        if (!en && !zh) {
          workoutEditMsg.hidden = false;
          workoutEditMsg.textContent = "Enter at least one title";
          return;
        }
        body = { english_title: en, chinese_title: zh };
        url = `/api/lessons/${encodeURIComponent(workoutEditLessonId)}`;
      } else {
        body = { category_id: editMoveCategory.value };
        url = `/api/lessons/${encodeURIComponent(workoutEditLessonId)}`;
      }
      const res = await fetch(url, {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(body),
      });
      const data = await res.json();
      if (data.ok === false) throw new Error(data.error || "Save failed");
      if (!res.ok) throw new Error(data.error || "Save failed");
      closeWorkoutEdit();
      await refreshCategoryWorkouts();
      await refreshCategories();
      await refreshDrills();
    } catch (err) {
      workoutEditMsg.hidden = false;
      workoutEditMsg.textContent = String(err.message || err);
    }
  }

  function updateLocalLanguageHint() {
    if (!localLanguageHint || !localLanguageSelect) return;
    const map = {
      auto: "Language: Auto-detect",
      en: "Language: English",
      zh: "Language: Chinese",
      ja: "Language: Japanese",
      ko: "Language: Korean",
    };
    localLanguageHint.textContent = map[localLanguageSelect.value] || "Language: Auto-detect";
  }

  function openAddModal() {
    pendingVideo = null;
    pendingSrt = null;
    pendingSrtZh = null;
    pendingLocal = null;
    fileVideo.value = "";
    fileSrt.value = "";
    if (fileSrtZh) fileSrtZh.value = "";
    if (fileLocalVideo) fileLocalVideo.value = "";
    pickedVideo.textContent = "none";
    pickedSrt.textContent = "none";
    if (pickedSrtZh) pickedSrtZh.textContent = "none (optional)";
    lessonTitleInput.value = "";
    importMsg.hidden = true;
    videoUrlInput.value = "";
    urlTitleInput.value = "";
    urlImportMsg.hidden = true;
    urlProgress.hidden = true;
    urlProgressMsg.textContent = "";
    resetUrlProgressSteps();
    activeUrlJobId = null;
    clearLocalSelection();
    localImportMsg.hidden = true;
    localProgress.hidden = true;
    localProgressMsg.textContent = "";
    resetLocalProgressSteps();
    activeLocalJobId = null;
    clearReadingSelection();
    readingImportMsg.hidden = true;
    readingProgress.hidden = true;
    readingProgressMsg.textContent = "";
    resetReadingProgressSteps();
    activeReadingJobId = null;
    if (readingVoiceSelect) readingVoiceSelect.value = "bm_george";
    setImportTab("url");
    setUrlImportBusy(false);
    setLocalImportBusy(false);
    setReadingImportBusy(false);
    fillCategorySelects(currentCategoryId || undefined);
    if (localLanguageSelect) localLanguageSelect.value = "auto";
    updateLocalLanguageHint();
    syncUrlCookiesHint();
    addModal.hidden = false;
    videoUrlInput.focus();
  }

  function syncUrlCookiesHint() {
    if (!urlCookiesHint || !urlCookiesSelect) return;
    const v = urlCookiesSelect.value || "auto";
    const map = {
      auto: "YouTube 常需浏览器已登录；Auto 会自动尝试 Chrome Cookie",
      chrome: "使用 Chrome 里已登录的 YouTube Cookie（推荐）",
      safari: "使用 Safari Cookie（需系统允许读取）",
      firefox: "使用 Firefox Cookie",
      edge: "使用 Edge Cookie",
      brave: "使用 Brave Cookie",
      file: "读取 ab_trainer/data/youtube_cookies.txt 或 ListeningX/youtube_cookies.txt",
      none: "不使用 Cookie（多数 YouTube 视频会失败）",
    };
    urlCookiesHint.textContent = map[v] || map.auto;
  }

  function closeAddModal() {
    if (urlImportBusy && activeUrlJobId) {
      cancelUrlImport();
      return;
    }
    if (localImportBusy && activeLocalJobId) {
      cancelLocalImport();
      return;
    }
    if (readingImportBusy && activeReadingJobId) {
      cancelReadingImport();
      return;
    }
    stopUrlPoll();
    stopLocalPoll();
    stopReadingPoll();
    addModal.hidden = true;
  }

  function setImportTab(tab) {
    const tabs = [
      ["url", "tabUrl"],
      ["local", "tabLocal"],
      ["reading", "tabReading"],
      ["files", "tabFiles"],
    ];
    tabs.forEach(([t, id]) => {
      const btn = document.getElementById(id);
      if (btn) btn.classList.toggle("active", t === tab);
    });
    importUrlPanel.hidden = tab !== "url";
    importLocalPanel.hidden = tab !== "local";
    if (importReadingPanel) importReadingPanel.hidden = tab !== "reading";
    importFilesPanel.hidden = tab !== "files";
  }

  function setImportTabsDisabled(busy) {
    ["tabUrl", "tabLocal", "tabReading", "tabFiles"].forEach((id) => {
      const el = document.getElementById(id);
      if (el) el.disabled = busy;
    });
  }

  function setUrlImportBusy(busy) {
    urlImportBusy = busy;
    btnDoUrlImport.disabled = busy;
    videoUrlInput.disabled = busy;
    urlTitleInput.disabled = busy;
    if (urlCookiesSelect) urlCookiesSelect.disabled = busy;
    setImportTabsDisabled(busy);
    document.getElementById("btnCloseModal").disabled = false;
    document.getElementById("btnCancelUrlImport").disabled = false;
    btnDoUrlImport.textContent = busy ? "Working…" : "Create Workout";
  }

  function setLocalImportBusy(busy) {
    localImportBusy = busy;
    btnDoLocalImport.disabled = busy || !pendingLocal;
    document.getElementById("btnChooseLocal").disabled = busy;
    if (fileLocalVideo) fileLocalVideo.disabled = busy;
    localTitleInput.disabled = busy;
    if (localLanguageSelect) localLanguageSelect.disabled = busy;
    setImportTabsDisabled(busy);
    document.getElementById("btnCancelLocalImport").disabled = false;
    btnDoLocalImport.textContent = busy ? "Working…" : "Create Workout";
  }

  function setReadingImportBusy(busy) {
    readingImportBusy = busy;
    if (btnDoReadingImport) btnDoReadingImport.disabled = busy || !pendingReading;
    const choose = document.getElementById("btnChooseReading");
    if (choose) choose.disabled = busy;
    if (fileReading) fileReading.disabled = busy;
    if (readingTitleInput) readingTitleInput.disabled = busy;
    if (readingVoiceSelect) readingVoiceSelect.disabled = busy;
    setImportTabsDisabled(busy);
    const cancelBtn = document.getElementById("btnCancelReadingImport");
    if (cancelBtn) cancelBtn.disabled = false;
    if (btnDoReadingImport) {
      btnDoReadingImport.textContent = busy ? "Working…" : "Create Reading";
    }
  }

  function clearLocalSelection() {
    pendingLocal = null;
    localFileMeta.hidden = true;
    localFileName.textContent = "—";
    localFileDuration.textContent = "—";
    localFileSize.textContent = "—";
    localTitleInput.value = "";
    btnDoLocalImport.disabled = true;
  }

  function showLocalSelection(file) {
    pendingLocal = file;
    localFileMeta.hidden = false;
    localFileName.textContent = file.name || "—";
    const kindEl = document.getElementById("localFileKind");
    if (kindEl) {
      kindEl.textContent = file.media_kind === "audio" ? "Audio" : "Video";
    }
    localFileDuration.textContent = file.duration_label || "—";
    localFileSize.textContent =
      file.size_mb != null ? `${file.size_mb} MB` : "—";
    if (!localTitleInput.value.trim() && file.name) {
      localTitleInput.value = file.name.replace(/\.[^.]+$/, "").replace(/[_-]+/g, " ");
    }
    btnDoLocalImport.disabled = localImportBusy;
    applyLocalProgressLabels(file.media_kind === "audio" ? "audio" : "video");
    if (file.needs_convert) {
      localImportMsg.hidden = false;
      localImportMsg.textContent =
        "This format will be converted to a compatible MP4 (original file stays unchanged).";
    } else {
      localImportMsg.hidden = true;
    }
  }

  function applyLocalProgressLabels(kind) {
    const isAudio = kind === "audio";
    localProgress.querySelectorAll(".progress-steps li").forEach((li) => {
      if (li.dataset.step !== "converting") return;
      const active = isAudio
        ? li.dataset.audioActive || "正在读取音频…"
        : li.dataset.videoActive || "正在转换视频…";
      const done = isAudio
        ? li.dataset.audioDone || "音频已就绪"
        : li.dataset.videoDone || "视频已转换";
      li.dataset.activeLabel = active;
      li.dataset.doneLabel = done;
      if (!li.classList.contains("done") && !li.classList.contains("active")) {
        li.textContent = active;
      }
    });
  }

  function resetLocalProgressSteps() {
    localProgress.querySelectorAll(".progress-steps li").forEach((li) => {
      li.classList.remove("active", "done", "error");
      if (li.dataset.step === "downloading_model") li.hidden = true;
      const activeLabel = li.dataset.activeLabel;
      if (activeLabel) li.textContent = activeLabel;
    });
  }

  function updateLocalProgress(status, message) {
    localProgress.hidden = false;
    localProgressMsg.textContent = message || "";
    // Map legacy "preparing" to converting
    if (status === "preparing" || status === "queued") status = status === "queued" ? "queued" : "converting";
    const order = [
      "converting",
      "downloading_model",
      "extracting",
      "transcribing",
      "creating",
      "ready",
    ];
    let idx = order.indexOf(status);
    if (status === "queued") idx = 0;

    const modelStep = localProgress.querySelector('[data-step="downloading_model"]');
    if (modelStep) {
      modelStep.hidden = !(
        status === "downloading_model" ||
        (message || "").toLowerCase().includes("transcription model") ||
        (message || "").includes("转录模型")
      );
      if (
        status === "extracting" ||
        status === "transcribing" ||
        status === "creating" ||
        status === "ready"
      ) {
        if (status !== "downloading_model") modelStep.hidden = true;
      }
    }

    localProgress.querySelectorAll(".progress-steps li").forEach((li) => {
      const step = li.dataset.step;
      const stepIdx = order.indexOf(step);
      li.classList.remove("active", "done", "error");
      if (li.hidden) return;
      if (status === "error" || status === "cancelled") {
        if (stepIdx === Math.max(idx, 0)) li.classList.add("error");
        const activeLabel = li.dataset.activeLabel;
        if (activeLabel) li.textContent = activeLabel;
        return;
      }
      if (stepIdx < 0) return;
      if (stepIdx < idx) {
        li.classList.add("done");
        if (li.dataset.doneLabel) li.textContent = li.dataset.doneLabel;
        else if (li.dataset.activeLabel) li.textContent = li.dataset.activeLabel;
      } else if (stepIdx === idx) {
        li.classList.add("active");
        if (li.dataset.activeLabel) li.textContent = li.dataset.activeLabel;
      } else if (li.dataset.activeLabel) {
        li.textContent = li.dataset.activeLabel;
      }
    });
  }

  function stopLocalPoll() {
    if (localPollTimer) {
      clearInterval(localPollTimer);
      localPollTimer = null;
    }
  }

  async function cancelLocalImport() {
    const jobId = activeLocalJobId;
    stopLocalPoll();
    if (jobId) {
      try {
        await fetch(`/api/import-local/${encodeURIComponent(jobId)}/cancel`, {
          method: "POST",
        });
      } catch (_) {}
    }
    activeLocalJobId = null;
    setLocalImportBusy(false);
    updateLocalProgress("cancelled", "Cancelled");
    localImportMsg.hidden = false;
    localImportMsg.textContent = "Cancelled — background transcription stopped.";
  }

  async function chooseLocalViaFinder() {
    localImportMsg.hidden = true;
    document.getElementById("btnChooseLocal").textContent = "Opening Finder…";
    document.getElementById("btnChooseLocal").disabled = true;
    try {
      const res = await fetch("/api/pick-local-video", { method: "POST" });
      const data = await res.json();
      if (data.cancelled) return;
      if (!data.ok) throw new Error(data.error || "Could not pick file");
      showLocalSelection(data.file);
    } catch (err) {
      localImportMsg.hidden = false;
      localImportMsg.textContent = String(err.message || err);
    } finally {
      document.getElementById("btnChooseLocal").textContent = "Choose File";
      document.getElementById("btnChooseLocal").disabled = localImportBusy;
    }
  }

  async function stageLocalBrowserFile(file) {
    localImportMsg.hidden = true;
    if (!file) return;
    const name = file.name || "";
    if (
      !/\.(mp4|mov|mkv|m4v|webm|avi|wmv|rmvb|rm|mp3|m4a|wav|aac|flac|ogg)$/i.test(
        name,
      )
    ) {
      localImportMsg.hidden = false;
      localImportMsg.textContent =
        `文件类型不支持（${name}）。支持：MP4/MOV/MKV… 与 MP3/M4A/WAV/AAC/FLAC（大小写均可）`;
      return;
    }
    localImportMsg.hidden = false;
    localImportMsg.textContent = /\.(mp3|m4a|wav|aac|flac|ogg)$/i.test(name)
      ? "Reading audio file…"
      : "Uploading file…";
    try {
      const fd = new FormData();
      fd.append("video", file, file.name);
      const res = await fetch("/api/import-local/upload", { method: "POST", body: fd });
      const data = await res.json();
      if (!data.ok) throw new Error(data.error || "Upload failed");
      localImportMsg.hidden = true;
      showLocalSelection(data.file);
    } catch (err) {
      localImportMsg.hidden = false;
      localImportMsg.textContent = String(err.message || err);
    }
  }

  async function startLocalImport() {
    localImportMsg.hidden = true;
    if (!pendingLocal || !pendingLocal.path) {
      localImportMsg.hidden = false;
      localImportMsg.textContent = "Please select a video or audio file";
      return;
    }
    setLocalImportBusy(true);
    applyLocalProgressLabels(
      pendingLocal.media_kind === "audio" ? "audio" : "video",
    );
    resetLocalProgressSteps();
    updateLocalProgress("queued", "Starting…");
    try {
      const res = await fetch("/api/import-local", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          path: pendingLocal.path,
          title: localTitleInput.value.trim() || null,
          category_id: localCategorySelect?.value || null,
          language: localLanguageSelect?.value || "auto",
        }),
      });
      const data = await res.json();
      if (!data.ok) throw new Error(data.error || "Import failed");
      activeLocalJobId = data.job.job_id;
      updateLocalProgress(data.job.status || "preparing", data.job.message || "");
      stopLocalPoll();
      localPollTimer = setInterval(() => pollLocalJob(activeLocalJobId), 1000);
      await pollLocalJob(activeLocalJobId);
    } catch (err) {
      setLocalImportBusy(false);
      activeLocalJobId = null;
      updateLocalProgress("error", String(err.message || err));
      localImportMsg.hidden = false;
      localImportMsg.textContent = String(err.message || err);
    }
  }

  async function pollLocalJob(jobId) {
    if (!jobId) return;
    try {
      const res = await fetch(`/api/import-local/${encodeURIComponent(jobId)}`);
      if (!res.ok) throw new Error("Lost import job status");
      const job = await res.json();
      updateLocalProgress(job.status, job.message || job.error || "");
      if (job.status === "ready" && job.lesson_id) {
        stopLocalPoll();
        activeLocalJobId = null;
        setLocalImportBusy(false);
        addModal.hidden = true;
        await openLesson(job.lesson_id);
        return;
      }
      if (job.status === "error" || job.status === "cancelled") {
        stopLocalPoll();
        activeLocalJobId = null;
        setLocalImportBusy(false);
        localImportMsg.hidden = false;
        localImportMsg.textContent = job.error || job.message || "Import failed";
      }
    } catch (err) {
      stopLocalPoll();
      activeLocalJobId = null;
      setLocalImportBusy(false);
      localImportMsg.hidden = false;
      localImportMsg.textContent = String(err.message || err);
    }
  }

  function clearReadingSelection() {
    pendingReading = null;
    if (readingFileMeta) readingFileMeta.hidden = true;
    if (readingFileName) readingFileName.textContent = "—";
    if (readingFileKind) readingFileKind.textContent = "—";
    if (readingFileSize) readingFileSize.textContent = "—";
    if (readingTitleInput) readingTitleInput.value = "";
    if (btnDoReadingImport) btnDoReadingImport.disabled = true;
  }

  function showReadingSelection(file) {
    pendingReading = file;
    if (readingFileMeta) readingFileMeta.hidden = false;
    if (readingFileName) readingFileName.textContent = file.name || "—";
    if (readingFileKind) {
      readingFileKind.textContent = (file.suffix || PathSuffix(file.name) || "doc").toUpperCase();
    }
    if (readingFileSize) {
      readingFileSize.textContent =
        file.size_mb != null ? `${file.size_mb} MB` : "—";
    }
    if (readingTitleInput && !readingTitleInput.value.trim() && file.name) {
      readingTitleInput.value = file.name.replace(/\.[^.]+$/, "").replace(/[_-]+/g, " ");
    }
    if (btnDoReadingImport) btnDoReadingImport.disabled = readingImportBusy;
    if (readingImportMsg) readingImportMsg.hidden = true;
  }

  function PathSuffix(name) {
    const m = String(name || "").match(/(\.[^.]+)$/);
    return m ? m[1] : "";
  }

  function resetReadingProgressSteps() {
    if (!readingProgress) return;
    readingProgress.querySelectorAll(".progress-steps li").forEach((li) => {
      li.classList.remove("active", "done", "error");
      if (li.dataset.step === "reading") li.textContent = "正在读取文本…";
      if (li.dataset.step === "downloading_model") li.textContent = "正在准备 TTS 模型…";
      if (li.dataset.step === "synthesizing") li.textContent = "正在生成语音…";
      if (li.dataset.step === "creating") li.textContent = "正在创建课程…";
    });
  }

  function updateReadingProgress(status, message, job) {
    if (!readingProgress) return;
    readingProgress.hidden = false;
    if (readingProgressMsg) readingProgressMsg.textContent = message || "";
    const order = ["reading", "downloading_model", "synthesizing", "creating", "ready"];
    let mapped = status;
    if (status === "queued") mapped = "reading";
    let idx = order.indexOf(mapped);
    if (idx < 0) idx = 0;
    readingProgress.querySelectorAll(".progress-steps li").forEach((li) => {
      const step = li.dataset.step;
      const stepIdx = order.indexOf(step);
      li.classList.remove("active", "done", "error");
      if (status === "error" || status === "cancelled") {
        if (stepIdx === Math.max(idx, 0)) {
          li.classList.add("error");
          if (step === "reading" && message) li.textContent = message;
        }
        return;
      }
      if (stepIdx < 0) return;
      if (stepIdx < idx) li.classList.add("done");
      else if (stepIdx === idx) {
        li.classList.add("active");
        if (step === "synthesizing" && job && job.progress_total) {
          li.textContent = `正在生成语音 ${job.progress_current || 0} / ${job.progress_total}…`;
        } else if (step === "synthesizing") {
          li.textContent = "正在生成语音…";
        }
      }
    });
  }

  function stopReadingPoll() {
    if (readingPollTimer) {
      clearInterval(readingPollTimer);
      readingPollTimer = null;
    }
  }

  async function cancelReadingImport() {
    const jobId = activeReadingJobId;
    stopReadingPoll();
    if (jobId) {
      try {
        await fetch(`/api/import-reading/${encodeURIComponent(jobId)}/cancel`, {
          method: "POST",
        });
      } catch (_) {}
    }
    activeReadingJobId = null;
    setReadingImportBusy(false);
    updateReadingProgress("cancelled", "Cancelled");
    if (readingImportMsg) {
      readingImportMsg.hidden = false;
      readingImportMsg.textContent = "Cancelled — TTS stopped.";
    }
  }

  async function chooseReadingViaFinder() {
    if (readingImportBusy) return;
    try {
      const res = await fetch("/api/pick-reading-file", { method: "POST" });
      const data = await res.json();
      if (data.cancelled) return;
      if (!data.ok) throw new Error(data.error || "Picker failed");
      showReadingSelection(data.file);
    } catch (err) {
      if (readingImportMsg) {
        readingImportMsg.hidden = false;
        readingImportMsg.textContent = String(err.message || err);
      }
    }
  }

  async function uploadReadingFile(file) {
    const fd = new FormData();
    fd.append("document", file, file.name);
    const res = await fetch("/api/import-reading/upload", { method: "POST", body: fd });
    const data = await res.json();
    if (!data.ok) throw new Error(data.error || "Upload failed");
    showReadingSelection(data.file);
  }

  async function startReadingImport() {
    if (!pendingReading || readingImportBusy) return;
    if (readingImportMsg) readingImportMsg.hidden = true;
    setReadingImportBusy(true);
    resetReadingProgressSteps();
    updateReadingProgress("queued", "开始处理阅读材料…");
    try {
      const res = await fetch("/api/import-reading", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          path: pendingReading.path,
          title: (readingTitleInput && readingTitleInput.value.trim()) || null,
          category_id: readingCategorySelect?.value || null,
          voice: (readingVoiceSelect && readingVoiceSelect.value) || "bm_george",
        }),
      });
      const data = await res.json();
      if (!data.ok) throw new Error(data.error || "Import failed");
      activeReadingJobId = data.job.job_id;
      updateReadingProgress(
        data.job.status || "reading",
        data.job.message || "",
        data.job
      );
      stopReadingPoll();
      readingPollTimer = setInterval(() => pollReadingJob(activeReadingJobId), 1000);
      await pollReadingJob(activeReadingJobId);
    } catch (err) {
      setReadingImportBusy(false);
      activeReadingJobId = null;
      updateReadingProgress("error", String(err.message || err));
      if (readingImportMsg) {
        readingImportMsg.hidden = false;
        readingImportMsg.textContent = String(err.message || err);
      }
    }
  }

  async function pollReadingJob(jobId) {
    if (!jobId) return;
    try {
      const res = await fetch(`/api/import-reading/${encodeURIComponent(jobId)}`);
      if (!res.ok) throw new Error("Lost import job status");
      const job = await res.json();
      updateReadingProgress(job.status, job.message || job.error || "", job);
      if (job.status === "ready" && job.lesson_id) {
        stopReadingPoll();
        activeReadingJobId = null;
        setReadingImportBusy(false);
        addModal.hidden = true;
        await openLesson(job.lesson_id);
        return;
      }
      if (job.status === "error" || job.status === "cancelled") {
        stopReadingPoll();
        activeReadingJobId = null;
        setReadingImportBusy(false);
        if (readingImportMsg) {
          readingImportMsg.hidden = false;
          readingImportMsg.textContent = job.error || job.message || "Import failed";
        }
      }
    } catch (err) {
      stopReadingPoll();
      activeReadingJobId = null;
      setReadingImportBusy(false);
      if (readingImportMsg) {
        readingImportMsg.hidden = false;
        readingImportMsg.textContent = String(err.message || err);
      }
    }
  }

  function resetUrlProgressSteps() {
    urlProgress.querySelectorAll(".progress-steps li").forEach((li) => {
      li.classList.remove("active", "done", "error");
      if (li.dataset.step === "downloading_model") li.hidden = true;
    });
  }

  function updateUrlProgress(status, message) {
    urlProgress.hidden = false;
    urlProgressMsg.textContent = message || "";
    const msg = message || "";
    const audioFlow =
      /BBC|音频|找到音频|识别音频|\.mp3|\.m4a|\.wav/i.test(msg);
    const dlStep = urlProgress.querySelector('[data-step="downloading"]');
    if (dlStep) {
      dlStep.textContent = audioFlow
        ? dlStep.dataset.audioLabel || "正在下载音频…"
        : dlStep.dataset.videoLabel || "正在下载视频…";
    }
    const order = [
      "downloading",
      "downloading_model",
      "extracting",
      "transcribing",
      "creating",
      "ready",
    ];
    let idx = order.indexOf(status);
    if (status === "queued") idx = 0;

    const modelStep = urlProgress.querySelector('[data-step="downloading_model"]');
    if (modelStep) {
      modelStep.hidden = !(
        status === "downloading_model" ||
        (message || "").toLowerCase().includes("transcription model") ||
        (message || "").includes("转录模型")
      );
      if (
        status === "extracting" ||
        status === "transcribing" ||
        status === "creating" ||
        status === "ready"
      ) {
        // model already done — keep hidden unless we were on it
        if (status !== "downloading_model") modelStep.hidden = true;
      }
    }

    urlProgress.querySelectorAll(".progress-steps li").forEach((li) => {
      const step = li.dataset.step;
      const stepIdx = order.indexOf(step);
      li.classList.remove("active", "done", "error");
      if (li.hidden) return;
      if (status === "error" || status === "cancelled") {
        if (stepIdx === Math.max(idx, 0)) li.classList.add("error");
        return;
      }
      if (stepIdx < 0) return;
      if (stepIdx < idx) li.classList.add("done");
      else if (stepIdx === idx) li.classList.add("active");
    });
  }

  function stopUrlPoll() {
    if (urlPollTimer) {
      clearInterval(urlPollTimer);
      urlPollTimer = null;
    }
  }

  async function cancelUrlImport() {
    const jobId = activeUrlJobId;
    stopUrlPoll();
    if (jobId) {
      try {
        await fetch(`/api/import-url/${encodeURIComponent(jobId)}/cancel`, { method: "POST" });
      } catch (_) {}
    }
    activeUrlJobId = null;
    setUrlImportBusy(false);
    updateUrlProgress("cancelled", "Cancelled");
    urlImportMsg.hidden = false;
    urlImportMsg.textContent = "Cancelled — background transcription stopped.";
  }

  async function startUrlImport() {
    urlImportMsg.hidden = true;
    const url = videoUrlInput.value.trim();
    if (!url) {
      urlImportMsg.hidden = false;
      urlImportMsg.textContent = "Please paste a video URL";
      return;
    }
    setUrlImportBusy(true);
    resetUrlProgressSteps();
    updateUrlProgress("queued", "Starting…");
    try {
      const res = await fetch("/api/import-url", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          url,
          title: urlTitleInput.value.trim() || null,
          category_id: urlCategorySelect?.value || null,
          cookies: urlCookiesSelect?.value || "auto",
        }),
      });
      const data = await res.json();
      if (!data.ok) {
        throw new Error(data.error || "Import failed");
      }
      activeUrlJobId = data.job.job_id;
      updateUrlProgress(data.job.status || "downloading", data.job.message || "");
      stopUrlPoll();
      urlPollTimer = setInterval(() => pollUrlJob(activeUrlJobId), 1000);
      await pollUrlJob(activeUrlJobId);
    } catch (err) {
      setUrlImportBusy(false);
      activeUrlJobId = null;
      updateUrlProgress("error", String(err.message || err));
      urlImportMsg.hidden = false;
      urlImportMsg.textContent = String(err.message || err);
    }
  }

  async function pollUrlJob(jobId) {
    if (!jobId) return;
    try {
      const res = await fetch(`/api/import-url/${encodeURIComponent(jobId)}`);
      if (!res.ok) throw new Error("Lost import job status");
      const job = await res.json();
      updateUrlProgress(job.status, job.message || job.error || "");
      if (job.status === "ready" && job.lesson_id) {
        stopUrlPoll();
        activeUrlJobId = null;
        setUrlImportBusy(false);
        addModal.hidden = true;
        await openLesson(job.lesson_id);
        return;
      }
      if (job.status === "error" || job.status === "cancelled") {
        stopUrlPoll();
        activeUrlJobId = null;
        setUrlImportBusy(false);
        urlImportMsg.hidden = false;
        urlImportMsg.textContent = job.error || job.message || "Import failed";
      }
    } catch (err) {
      stopUrlPoll();
      activeUrlJobId = null;
      setUrlImportBusy(false);
      urlImportMsg.hidden = false;
      urlImportMsg.textContent = String(err.message || err);
    }
  }

  function setPending({ videoFile, srtFile, srtZhFile }) {
    if (videoFile) {
      pendingVideo = videoFile;
      pickedVideo.textContent = videoFile.name;
      if (!lessonTitleInput.value.trim()) {
        lessonTitleInput.value = titleFromFilename(videoFile.name);
      }
    }
    if (srtFile) {
      pendingSrt = srtFile;
      pickedSrt.textContent = srtFile.name;
    }
    if (srtZhFile) {
      pendingSrtZh = srtZhFile;
      if (pickedSrtZh) pickedSrtZh.textContent = srtZhFile.name;
    }
  }

  function looksLikeZhSrtName(name) {
    const n = String(name || "").toLowerCase();
    return (
      n.includes(".zh.srt") ||
      n.includes("_zh.srt") ||
      n.includes("-zh.srt") ||
      n.includes("chinese") ||
      /(^|[_\-.])zh[_\-.]/.test(n) ||
      n.includes("中文")
    );
  }

  function takeFiles(fileList) {
    let v = null;
    const srts = [];
    for (const f of Array.from(fileList || [])) {
      const n = f.name.toLowerCase();
      if (n.endsWith(".mp4")) v = f;
      if (n.endsWith(".srt")) srts.push(f);
    }
    let sEn = null;
    let sZh = null;
    if (srts.length === 1) {
      sEn = srts[0];
    } else if (srts.length >= 2) {
      const zhNamed = srts.filter((f) => looksLikeZhSrtName(f.name));
      const enNamed = srts.filter((f) => !looksLikeZhSrtName(f.name));
      if (zhNamed.length && enNamed.length) {
        sZh = zhNamed[0];
        sEn = enNamed[0];
      } else {
        sEn = srts[0];
        sZh = srts[1];
      }
    }
    setPending({ videoFile: v, srtFile: sEn, srtZhFile: sZh });
  }

  async function createLesson() {
    importMsg.hidden = true;
    if (!pendingVideo || !pendingSrt) {
      importMsg.hidden = false;
      importMsg.textContent = "Please choose video (.mp4) and English subtitle (.srt)";
      return;
    }
    if (!stemsMatch(pendingVideo.name, pendingSrt.name)) {
      const ok = confirm(
        `Filenames look different:\n\nMP4: ${pendingVideo.name}\nEnglish SRT: ${pendingSrt.name}\n\nImport as one workout anyway?`
      );
      if (!ok) return;
    }
    const fd = new FormData();
    fd.append("video", pendingVideo, pendingVideo.name);
    fd.append("srt", pendingSrt, pendingSrt.name);
    if (pendingSrtZh) fd.append("srt_zh", pendingSrtZh, pendingSrtZh.name);
    fd.append("title", lessonTitleInput.value.trim() || titleFromFilename(pendingVideo.name));
    fd.append("category_id", filesCategorySelect?.value || "");
    fd.append("force", "1");
    const btn = document.getElementById("btnDoImport");
    btn.disabled = true;
    btn.textContent = "Creating…";
    try {
      const res = await fetch("/api/lessons", { method: "POST", body: fd });
      const data = await res.json();
      if (!data.ok) {
        importMsg.hidden = false;
        importMsg.textContent = data.error || data.message || "Import failed";
        return;
      }
      closeAddModal();
      await openLesson(data.lesson.lesson_id);
    } catch (err) {
      importMsg.hidden = false;
      importMsg.textContent = String(err);
    } finally {
      btn.disabled = false;
      btn.textContent = "Create Workout";
    }
  }

  // ---------- Open workout ----------

  async function openLesson(lessonId) {
    if (!lessonId) {
      showLibrary("Workout not found");
      return;
    }
    if (opening && currentLessonId === lessonId) return;
    await flushNotesNow();
    opening = true;
    currentLessonId = lessonId;
    currentDrillId = null;
    drillMode = false;
    drillPickIds = new Set();
    setHash(lessonId);
    bootError.hidden = true;

    try {
      const metaRes = await fetch(api(""));
      if (metaRes.status === 404) {
        showLibrary(`Workout not found: ${lessonId}`);
        return;
      }
      if (!metaRes.ok) throw new Error(`Failed to load workout (${metaRes.status})`);
      const meta = await metaRes.json();

      const [segData, notesData, handData, zhData] = await Promise.all([
        fetch(api("/segments")).then((r) => r.json()),
        fetch(api("/notes")).then((r) => r.json()).catch(() => ({ notes: [] })),
        fetch(api("/handwriting")).then((r) => r.json()).catch(() => ({ pages: [] })),
        fetch(api("/translations")).then((r) => r.json()).catch(() => ({ translations: [] })),
      ]);

      segments = segData.segments || [];
      rememberWhisperWords(segments);
      canUndoMerge = !!segData.can_undo_merge;
      currentIndex = -1;
      looping = false;
      mediaLooping = false;
      clearAbRepeat();
      padBefore = PAD_BEFORE0;
      padAfter = PAD_AFTER0;
      ccOn = false;
      textTrack = null;
      activeNoteCell = null;
      dirtyNoteIds = new Set();
      notesById = {};
      (notesData.notes || []).forEach((n) => {
        if (n && n.segment_id != null) {
          notesById[String(n.segment_id)] = n.note_html || "";
        }
      });
      handwritingById = {};
      dirtyHandIds = new Set();
      (handData.pages || []).forEach((p) => {
        if (p && p.segment_id != null && Array.isArray(p.strokes) && p.strokes.length) {
          handwritingById[String(p.segment_id)] = {
            width: Number(p.width) || 1,
            height: Number(p.height) || 1,
            strokes: p.strokes,
          };
        }
      });
      translationsById = {};
      zhVisibleIds = new Set(); // always hide Chinese when opening a lesson
      if (typeof zhPendingIds !== "undefined") zhPendingIds.clear();
      (zhData.translations || []).forEach((t) => {
        if (t && t.segment_id != null && t.text_zh) {
          translationsById[String(t.segment_id)] = String(t.text_zh);
        }
      });
      translationApiAvailable = !!(zhData.available || (zhData.status && zhData.status.available));
      setHandwriteMode(false);
      updateLoopButton();
      updateLoopMediaButton();
      updateCCButton();
      setNotesStatus("");
      updateGenAllZhButton();
      syncUndoMergeButton();

      libraryView.hidden = true;
      trainerView.hidden = false;

      trainerTitle.textContent = displayLessonTitle(meta);
      metaEl.textContent =
        meta.lesson_kind === "reading"
          ? `${segments.length} paragraphs`
          : `${segments.length} cues`;
      document.title = `${displayLessonTitle(meta)} · Listening Ripper X`;

      setLessonMediaKind(meta.media_kind === "audio" ? "audio" : "video");
      applyReadingLabels(meta.lesson_kind === "reading");
      video.pause();
      video.src = api("/video");
      video.load();

      renderStudyRows();
      updateRangeInfo();
      // If second-screen board is already open, resync lesson/segment
      if (segments.length && currentIndex < 0) {
        /* keep board waiting until a cue is selected */
      } else {
        notifyBoardFocus();
      }

      const onMeta = () => {
        updateTimeLabel();
        syncAudioSeek();
        if (lessonMediaKind === "video") setupCaptions();
      };
      if (video.readyState >= 1) onMeta();
      else video.addEventListener("loadedmetadata", onMeta, { once: true });
    } catch (err) {
      console.error(err);
      showLibrary(String(err.message || err));
    } finally {
      opening = false;
    }
  }

  // ---------- Notes ----------

  function collectDirtyPayload() {
    const updates = [];
    dirtyNoteIds.forEach((sid) => {
      const el = studyRows.querySelector(`.note-cell[data-segment-id="${sid}"]`);
      const html = el ? el.innerHTML : notesById[sid] || "";
      notesById[sid] = html;
      updates.push({ segment_id: Number(sid), note_html: html });
    });
    return updates;
  }

  function scheduleNoteSave(segmentId) {
    if (!currentLessonId || suppressNotesInput) return;
    dirtyNoteIds.add(String(segmentId));
    setNotesStatus("Saving…");
    if (notesTimer) clearTimeout(notesTimer);
    notesTimer = setTimeout(() => {
      saveDirtyNotes();
    }, NOTES_DEBOUNCE_MS);
  }

  async function saveDirtyNotes() {
    if (!currentLessonId || !dirtyNoteIds.size || notesSaving) return;
    notesSaving = true;
    const lessonId = currentLessonId;
    const updates = collectDirtyPayload();
    dirtyNoteIds = new Set();
    try {
      const res = await fetch(`/api/lessons/${encodeURIComponent(lessonId)}/notes`, {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ notes: updates }),
      });
      if (!res.ok) throw new Error("save failed");
      if (currentLessonId === lessonId) {
        if (dirtyNoteIds.size) scheduleNoteSave([...dirtyNoteIds][0]);
        else setNotesStatus("Saved");
      }
    } catch (_) {
      if (currentLessonId === lessonId) {
        updates.forEach((u) => dirtyNoteIds.add(String(u.segment_id)));
        setNotesStatus("Save failed");
      }
    } finally {
      notesSaving = false;
      if (dirtyNoteIds.size && currentLessonId === lessonId) {
        scheduleNoteSave([...dirtyNoteIds][0]);
      }
    }
  }

  async function flushNotesNow() {
    if (notesTimer) {
      clearTimeout(notesTimer);
      notesTimer = null;
    }
    if (dirtyNoteIds.size && currentLessonId) {
      await saveDirtyNotes();
    }
    await flushHandwritingNow();
  }

  function emptyInkPage() {
    return { width: 1, height: 1, strokes: [] };
  }

  function getInkPage(sid) {
    const key = String(sid);
    if (!handwritingById[key]) handwritingById[key] = emptyInkPage();
    return handwritingById[key];
  }

  function markInkDirty(sid) {
    dirtyHandIds.add(String(sid));
    setNotesStatus("Saving…");
    if (inkTimer) clearTimeout(inkTimer);
    inkTimer = setTimeout(() => {
      saveDirtyHandwriting();
    }, INK_DEBOUNCE_MS);
  }

  async function saveDirtyHandwriting() {
    if (!currentLessonId || !dirtyHandIds.size || inkSaving) return;
    inkSaving = true;
    const lessonId = currentLessonId;
    const pages = [];
    dirtyHandIds.forEach((sid) => {
      const page = handwritingById[sid] || emptyInkPage();
      pages.push({
        segment_id: Number(sid),
        width: page.width || 1,
        height: page.height || 1,
        strokes: page.strokes || [],
      });
    });
    dirtyHandIds = new Set();
    try {
      const res = await fetch(`/api/lessons/${encodeURIComponent(lessonId)}/handwriting`, {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ pages }),
      });
      if (!res.ok) throw new Error("handwriting save failed");
      setNotesStatus("Saved");
      pages.forEach((p) => {
        postToBoard({
          type: "ink-saved",
          lessonId,
          segmentId: Number(p.segment_id),
        });
      });
      setTimeout(() => {
        if (notesStatus.textContent === "Saved") setNotesStatus("");
      }, 1200);
    } catch (err) {
      console.error(err);
      setNotesStatus("Save failed");
    } finally {
      inkSaving = false;
    }
  }

  async function flushHandwritingNow() {
    if (inkTimer) {
      clearTimeout(inkTimer);
      inkTimer = null;
    }
    if (dirtyHandIds.size && currentLessonId) {
      await saveDirtyHandwriting();
    }
  }

  function updateInkPointerHint(e) {
    if (!inkPointerHint) return;
    const t = e.pointerType || "?";
    const p = typeof e.pressure === "number" ? e.pressure : NaN;
    const pLabel = Number.isFinite(p) ? p.toFixed(2) : "—";
    inkPointerHint.textContent = `${t} · ${pLabel}`;
    inkPointerHint.title = `pointerType=${t}, pressure=${pLabel}`;
  }

  function setInkTool(tool) {
    inkTool = tool === "eraser" ? "eraser" : "pen";
    btnInkPen?.setAttribute("aria-pressed", inkTool === "pen" ? "true" : "false");
    btnInkEraser?.setAttribute("aria-pressed", inkTool === "eraser" ? "true" : "false");
    studyRows.querySelectorAll("canvas.note-ink").forEach((c) => {
      c.classList.toggle("is-eraser", inkTool === "eraser");
    });
  }

  function setInkSize(size) {
    if (size !== "thin" && size !== "mid" && size !== "thick") size = "mid";
    inkSize = size;
    btnInkThin?.setAttribute("aria-pressed", inkSize === "thin" ? "true" : "false");
    btnInkMid?.setAttribute("aria-pressed", inkSize === "mid" ? "true" : "false");
    btnInkThick?.setAttribute("aria-pressed", inkSize === "thick" ? "true" : "false");
  }

  function syncNotesInkOffset() {
    const inkRow = document.querySelector(".notes-tools-row-ink");
    const pane = document.getElementById("studyPane");
    if (!inkRow || !pane) return;
    pane.style.setProperty("--notes-ink-h", `${Math.ceil(inkRow.getBoundingClientRect().height)}px`);
  }

  function setHandwriteMode(on) {
    if (!on) commitActiveStroke();
    handwriteMode = !!on;
    document.body.classList.toggle("handwrite-on", handwriteMode);
    btnHandwrite?.setAttribute("aria-pressed", handwriteMode ? "true" : "false");
    inkOnlyTools().forEach((el) => {
      el.hidden = !handwriteMode;
    });
    if (handwriteMode) {
      setInkTool(inkTool || "pen");
      setInkSize(inkSize || "mid");
    }
    syncInkCanvases();
    requestAnimationFrame(syncNotesInkOffset);
  }

  function strokeWidthFor(sizeKey, pressure) {
    const base = INK_SIZES[sizeKey] || INK_SIZES.mid;
    const p = Number.isFinite(pressure) && pressure > 0 ? pressure : 0.5;
    // Mild pressure modulation; if pressure is stuck, looks like fixed width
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

    // Mid-point quadratic smoothing → fewer sharp kinks when writing fast
    for (let i = 1; i < pts.length - 1; i++) {
      const p0 = pts[i - 1];
      const p1 = pts[i];
      const p2 = pts[i + 1];
      const x0 = ((p0[0] + p1[0]) / 2) * w;
      const y0 = ((p0[1] + p1[1]) / 2) * h;
      const x1 = p1[0] * w;
      const y1 = p1[1] * h;
      const x2 = ((p1[0] + p2[0]) / 2) * w;
      const y2 = ((p1[1] + p2[1]) / 2) * h;
      ctx.beginPath();
      ctx.lineWidth = strokeWidthFor(sizeKey, p1[2] != null ? p1[2] : 0.5);
      ctx.moveTo(x0, y0);
      ctx.quadraticCurveTo(x1, y1, x2, y2);
      ctx.stroke();
    }
  }

  function redrawInkCanvas(canvas, page) {
    const ctx = canvas.getContext("2d");
    if (!ctx) return;
    const w = canvas.width;
    const h = canvas.height;
    ctx.clearRect(0, 0, w, h);
    for (const stroke of page?.strokes || []) {
      drawStroke(ctx, stroke, w, h);
    }
  }

  function eraseNear(page, nx, ny) {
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

  function resizeInkCanvas(canvas, pane) {
    const rect = pane.getBoundingClientRect();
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
    return { cssW, cssH };
  }

  function syncInkCanvases() {
    studyRows.querySelectorAll(".note-pane").forEach((pane) => {
      const sid = pane.dataset.segmentId;
      const canvas = pane.querySelector("canvas.note-ink");
      if (!canvas || !sid) return;
      const page = handwritingById[sid];
      const hasInk = !!(page && page.strokes && page.strokes.length);
      pane.classList.toggle("has-ink", hasInk);
      const isActive =
        handwriteMode &&
        currentIndex >= 0 &&
        segments[currentIndex] &&
        String(segments[currentIndex].id) === sid;
      pane.classList.toggle("is-inking", isActive);
      if (hasInk || isActive) {
        canvas.hidden = false;
        resizeInkCanvas(canvas, pane);
        redrawInkCanvas(canvas, page || emptyInkPage());
      } else {
        canvas.hidden = true;
      }
      canvas.style.pointerEvents = isActive ? "auto" : "none";
      canvas.classList.toggle("is-eraser", isActive && inkTool === "eraser");
    });
  }

  function pushStrokePoint(stroke, pt) {
    const pts = stroke.points;
    if (!pts.length) {
      pts.push(pt);
      return true;
    }
    const last = pts[pts.length - 1];
    const dx = pt[0] - last[0];
    const dy = pt[1] - last[1];
    if (dx * dx + dy * dy < INK_MIN_DIST2) {
      // Keep freshest pressure on the last sample
      last[2] = pt[2];
      return false;
    }
    pts.push(pt);
    return true;
  }

  function commitActiveStroke() {
    if (!inkDrawing) {
      currentStroke = null;
      activeInkSid = null;
      activeInkPointerId = null;
      return;
    }
    const sid = activeInkSid;
    if (
      sid &&
      inkTool === "pen" &&
      currentStroke &&
      currentStroke.points &&
      currentStroke.points.length >= 2
    ) {
      const page = getInkPage(sid);
      page.strokes.push(currentStroke);
      markInkDirty(sid);
      const pane = studyRows.querySelector(`.note-pane[data-segment-id="${sid}"]`);
      const canvas = pane?.querySelector("canvas.note-ink");
      if (canvas) redrawInkCanvas(canvas, page);
      if (pane) pane.classList.toggle("has-ink", page.strokes.length > 0);
    }
    inkDrawing = false;
    currentStroke = null;
    activeInkSid = null;
    activeInkPointerId = null;
  }

  function bindInkCanvas(canvas, pane, sid) {
    const pointFromEvent = (e) => {
      const rect = canvas.getBoundingClientRect();
      const nx = (e.clientX - rect.left) / Math.max(1, rect.width);
      const ny = (e.clientY - rect.top) / Math.max(1, rect.height);
      const pressure = typeof e.pressure === "number" ? e.pressure : 0.5;
      return [
        Math.min(1, Math.max(0, nx)),
        Math.min(1, Math.max(0, ny)),
        pressure,
      ];
    };

    const endStroke = (e) => {
      if (!inkDrawing || activeInkSid !== String(sid)) return;
      if (
        activeInkPointerId != null &&
        e &&
        e.pointerId != null &&
        e.pointerId !== activeInkPointerId
      ) {
        return;
      }
      if (e) {
        updateInkPointerHint(e);
        try {
          canvas.releasePointerCapture(e.pointerId);
        } catch (_) {
          /* ignore */
        }
      }
      commitActiveStroke();
    };

    canvas.addEventListener("pointerdown", (e) => {
      if (!handwriteMode) return;
      // Accept pen, mouse, and touch — Wacom may appear as mouse on some setups
      if (e.pointerType === "touch" && e.isPrimary === false) return;
      e.preventDefault();
      e.stopPropagation();
      updateInkPointerHint(e);

      // Finish any in-progress stroke before switching segment
      if (activeInkSid && activeInkSid !== String(sid)) commitActiveStroke();

      const idx = segments.findIndex((s) => String(s.id) === String(sid));
      if (idx >= 0 && idx !== currentIndex) {
        selectSegment(idx, { autoplay: false });
      }

      try {
        canvas.setPointerCapture(e.pointerId);
      } catch (_) {
        /* ignore */
      }
      inkDrawing = true;
      activeInkSid = String(sid);
      activeInkPointerId = e.pointerId;
      const page = getInkPage(sid);
      const { cssW, cssH } = resizeInkCanvas(canvas, pane);
      page.width = cssW;
      page.height = cssH;
      const pt = pointFromEvent(e);
      if (inkTool === "eraser") {
        eraseNear(page, pt[0], pt[1]);
        redrawInkCanvas(canvas, page);
        markInkDirty(sid);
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
      if (!inkDrawing || activeInkSid !== String(sid)) return;
      if (activeInkPointerId != null && e.pointerId !== activeInkPointerId) return;
      // Pen/mouse lifted but move still fires → end stroke (avoids jump lines)
      if (e.buttons === 0) {
        endStroke(e);
        return;
      }
      e.preventDefault();
      updateInkPointerHint(e);
      const page = getInkPage(sid);
      const pt = pointFromEvent(e);
      if (inkTool === "eraser") {
        eraseNear(page, pt[0], pt[1]);
        redrawInkCanvas(canvas, page);
        markInkDirty(sid);
        return;
      }
      if (!currentStroke) return;
      if (!pushStrokePoint(currentStroke, pt)) return;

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

    canvas.addEventListener("pointerup", endStroke);
    canvas.addEventListener("pointercancel", endStroke);
    canvas.addEventListener("lostpointercapture", (e) => {
      if (inkDrawing && activeInkSid === String(sid)) endStroke(e);
    });
  }

  function clearActiveInk() {
    commitActiveStroke();
    if (currentIndex < 0 || !segments[currentIndex]) return;
    const sid = String(segments[currentIndex].id);
    handwritingById[sid] = emptyInkPage();
    markInkDirty(sid);
    syncInkCanvases();
  }

  const CUE_MARK_RED = "#b54a3c";
  const CUE_MARK_BLUE = "#1f8fff";

  function isCueEditTarget(el) {
    return !!(el && el.classList && el.classList.contains("cue-edit-area"));
  }

  function captureCueSelection() {
    const sel = window.getSelection();
    if (!sel || sel.rangeCount === 0 || sel.isCollapsed) return;
    const range = sel.getRangeAt(0);
    const root = activeCueEdit || document.activeElement;
    if (!isCueEditTarget(root)) return;
    if (!root.contains(range.commonAncestorContainer)) return;
    try {
      savedCueRange = range.cloneRange();
    } catch (_) {
      savedCueRange = null;
    }
  }

  function restoreCueSelection(cell) {
    if (!savedCueRange || !cell) return false;
    try {
      if (!cell.contains(savedCueRange.commonAncestorContainer)) return false;
      const sel = window.getSelection();
      if (!sel) return false;
      sel.removeAllRanges();
      sel.addRange(savedCueRange);
      return !sel.isCollapsed;
    } catch (_) {
      return false;
    }
  }

  function applyFormat(cmd) {
    const cell =
      activeCueEdit ||
      activeNoteCell ||
      (document.activeElement?.classList?.contains("cue-edit-area")
        ? document.activeElement
        : null) ||
      (document.activeElement?.classList?.contains("note-cell")
        ? document.activeElement
        : null);
    if (!cell) return;
    const isCue = isCueEditTarget(cell);
    if (isCue) {
      cell.focus();
      restoreCueSelection(cell);
    } else {
      cell.focus();
    }

    if (cmd === "bold") {
      document.execCommand("bold", false);
    } else if (cmd === "red") {
      document.execCommand("styleWithCSS", false, true);
      document.execCommand("foreColor", false, isCue ? CUE_MARK_RED : "#c62828");
    } else if (cmd === "blue") {
      document.execCommand("styleWithCSS", false, true);
      document.execCommand("foreColor", false, CUE_MARK_BLUE);
    } else if (cmd === "underline") {
      document.execCommand("underline", false);
    } else if (cmd === "highlight") {
      document.execCommand("styleWithCSS", false, true);
      const ok = document.execCommand("hiliteColor", false, "#fff59d");
      if (!ok) document.execCommand("backColor", false, "#fff59d");
    } else if (cmd === "clear") {
      document.execCommand("removeFormat", false);
      document.execCommand("unlink", false);
      // Also clear leftover color/underline spans from contenteditable.
      document.execCommand("styleWithCSS", false, true);
      try {
        document.execCommand("foreColor", false, "inherit");
      } catch (_) {}
    }

    if (isCue) {
      captureCueSelection();
      scheduleCueEditSave(cell);
    } else if (cell.classList.contains("note-cell")) {
      syncNoteEmptyClass(cell);
      scheduleNoteSave(cell.dataset.segmentId);
    }
  }

  function scheduleCueEditSave(area) {
    const cue = area?.closest?.(".cue-cell");
    if (!cue) return;
    const row = cue.closest(".study-row");
    const index = row ? Number(row.dataset.index) : editingIndex;
    if (!Number.isFinite(index) || index < 0) return;
    if (cueSaveTimer) clearTimeout(cueSaveTimer);
    setNotesStatus("Saving…");
    cueSaveTimer = setTimeout(() => {
      cueSaveTimer = null;
      saveCueEdit(cue, index, { keepEditing: true });
    }, 450);
  }

  // ---------- Player / study rows ----------

  let editingIndex = -1;

  function displayText(seg) {
    if (seg.edited_text != null && String(seg.edited_text).trim()) {
      return String(seg.edited_text).trim();
    }
    return seg.original_text != null ? seg.original_text : seg.text;
  }

  /** Full plain-text transcript for one segment (rich-text safe). Never uses window.getSelection(). */
  function plainTranscriptForTranslate(seg, cue) {
    // 0) If currently editing, prefer the live contenteditable (full paragraph).
    const editArea = cue?.querySelector?.(".cue-edit-area");
    if (editArea && !editArea.hidden) {
      const liveEdit = String(editArea.innerText || editArea.textContent || "")
        .replace(/\u00a0/g, " ")
        .replace(/\s+/g, " ")
        .trim();
      if (liveEdit) return liveEdit;
    }
    // 1) Live DOM: whole .cue-text (all spans/strong/u), not selection / last child
    const textEl = cue?.querySelector?.(".cue-text");
    if (textEl) {
      const live = String(textEl.innerText || textEl.textContent || "")
        .replace(/\u00a0/g, " ")
        .replace(/\s+/g, " ")
        .trim();
      if (live) return live;
    }
    // 2) Saved rich HTML → plain
    if (seg?.edited_html && String(seg.edited_html).trim()) {
      const fromHtml = htmlToPlain(seg.edited_html).replace(/\s+/g, " ").trim();
      if (fromHtml) return fromHtml;
    }
    // 3) Saved plain / original
    return String(displayText(seg) || "")
      .replace(/\s+/g, " ")
      .trim();
  }

  function originalText(seg) {
    return seg.original_text != null ? seg.original_text : seg.text;
  }

  function rememberWhisperWords(list) {
    (list || []).forEach((seg) => {
      if (seg.word_timing_source === "whisper" && Array.isArray(seg.words) && seg.words.length) {
        seg._whisperWords = seg.words.map((w) => ({
          word: w.word,
          start: w.start,
          end: w.end,
        }));
      }
    });
  }

  function applySegmentEditResult(index, data) {
    const seg = segments[index];
    if (!seg) return;
    seg.original_text = data.original_text != null ? data.original_text : originalText(seg);
    seg.edited_text = data.edited_text;
    seg.edited_html = data.edited_html || null;
    seg.text = data.text;
    seg.is_edited = !!data.is_edited;
    reconcileWordTiming(seg);
    setupCaptions();
  }

  function normWordToken(s) {
    return String(s || "")
      .toLowerCase()
      .replace(/[\u2019\u2018]/g, "'")
      .replace(/[^a-z0-9']/g, "");
  }

  /** After EN edit: keep whisper timings only if tokens still match; else sentence-level. */
  function reconcileWordTiming(seg) {
    if (!seg) return;
    const tokens = String(seg.text || "").match(/\S+/g) || [];
    const backup = Array.isArray(seg._whisperWords) ? seg._whisperWords : null;
    const current = Array.isArray(seg.words) ? seg.words : [];
    const pool = backup && backup.length ? backup : current;
    const src = seg.word_timing_source || "";

    if ((src === "whisper" || backup) && pool.length) {
      if (
        pool.length === tokens.length &&
        tokens.every((t, i) => normWordToken(t) === normWordToken(pool[i].word))
      ) {
        seg.words = tokens.map((t, i) => ({
          word: t,
          start: Number(pool[i].start),
          end: Number(pool[i].end),
        }));
        seg.word_timing_source = "whisper";
        return;
      }
      seg.words = [];
      seg.word_timing_source = "unavailable";
      return;
    }

    // Old lessons / estimated: re-weight from current display text
    if (tokens.length) {
      seg.words = estimateWordTimingClient(tokens, Number(seg.start), Number(seg.end));
      seg.word_timing_source = "estimated";
    } else {
      seg.words = [];
      seg.word_timing_source = "none";
    }
  }

  function estimateWordTimingClient(tokens, start, end) {
    if (!tokens.length) return [];
    let s = Number(start) || 0;
    let e = Number(end) || s;
    if (e <= s) e = s + Math.max(0.4, 0.12 * tokens.length);
    const dur = e - s;
    const weights = tokens.map((tok, i) => {
      const core = normWordToken(tok) || tok;
      let w = Math.max(1, core.length);
      if (i > 0) {
        const prev = tokens[i - 1];
        if (/[,;:]$/.test(prev)) w += 1.2;
        else if (/[.!?]$/.test(prev)) w += 0.4;
      }
      return w;
    });
    const total = weights.reduce((a, b) => a + b, 0) || 1;
    const out = [];
    let t = s;
    for (let i = 0; i < tokens.length; i++) {
      const slice = dur * (weights[i] / total);
      const we = i === tokens.length - 1 ? e : t + slice;
      out.push({ word: tokens[i], start: Math.round(t * 1000) / 1000, end: Math.round(we * 1000) / 1000 });
      t = we;
    }
    return out;
  }

  function setCueFormatToolbarVisible(show) {
    if (cueFormatToolbar) cueFormatToolbar.hidden = !show;
  }

  function exitEditMode(cue, index, { restoreDom = true } = {}) {
    if (cueSaveTimer) {
      clearTimeout(cueSaveTimer);
      cueSaveTimer = null;
    }
    if (editingIndex === index) editingIndex = -1;
    cue.classList.remove("is-editing");
    if (activeCueEdit && cue.contains(activeCueEdit)) activeCueEdit = null;
    savedCueRange = null;
    setCueFormatToolbarVisible(false);
    if (!restoreDom) return;
    const seg = segments[index];
    const textEl = cue.querySelector(".cue-text");
    const area = cue.querySelector(".cue-edit-area");
    const actions = cue.querySelector(".cue-edit-actions");
    const editBtn = cue.querySelector(".cue-edit-btn");
    if (textEl) {
      textEl.hidden = false;
      setCueDisplay(textEl, seg);
    }
    if (area) {
      area.hidden = true;
      area.innerHTML = "";
    }
    if (actions) actions.hidden = true;
    if (editBtn) editBtn.hidden = false;
    updateEditedMark(cue, seg);
  }

  function updateEditedMark(cue, seg) {
    const mark = cue.querySelector(".edited-mark");
    if (!mark) return;
    const hasHtml = !!(seg.edited_html && String(seg.edited_html).trim());
    const edited = !!(
      seg.is_edited ||
      hasHtml ||
      (seg.edited_text && seg.edited_text !== originalText(seg))
    );
    mark.hidden = !edited;
  }

  async function enterEditMode(cue, index) {
    if (editingIndex >= 0 && editingIndex !== index) {
      const prev = studyRows.querySelector(`.study-row[data-index="${editingIndex}"] .cue-cell`);
      if (prev) {
        // Persist marks before switching away from another cue.
        await saveCueEdit(prev, editingIndex, { keepEditing: false });
      }
    }
    const seg = segments[index];
    editingIndex = index;
    cue.classList.add("is-editing");
    const textEl = cue.querySelector(".cue-text");
    const area = cue.querySelector(".cue-edit-area");
    const actions = cue.querySelector(".cue-edit-actions");
    const editBtn = cue.querySelector(".cue-edit-btn");
    if (textEl) textEl.hidden = true;
    if (editBtn) editBtn.hidden = true;
    if (area) {
      area.hidden = false;
      if (seg.edited_html && String(seg.edited_html).trim()) {
        area.innerHTML = seg.edited_html;
      } else {
        area.innerHTML = escapeHtml(displayText(seg));
      }
      area.focus();
      activeCueEdit = area;
      savedCueRange = null;
    }
    if (actions) actions.hidden = false;
    setCueFormatToolbarVisible(true);
  }

  async function saveCueEdit(cue, index, { keepEditing = false } = {}) {
    const seg = segments[index];
    const area = cue.querySelector(".cue-edit-area");
    if (!seg || !area || !currentLessonId) return;
    if (cueSaveTimer) {
      clearTimeout(cueSaveTimer);
      cueSaveTimer = null;
    }
    const edited_html = area.innerHTML;
    const edited_text = htmlToPlain(edited_html);
    const btn = cue.querySelector(".cue-save");
    if (btn) btn.disabled = true;
    setNotesStatus("Saving…");
    try {
      const res = await fetch(api("/transcript-edits"), {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ segment_id: seg.id, edited_text, edited_html }),
      });
      const data = await res.json();
      if (!res.ok || !data.ok) throw new Error(data.error || "save failed");
      applySegmentEditResult(index, data);
      if (keepEditing) {
        // Keep caret/selection; refresh in-memory display only.
        updateEditedMark(cue, segments[index]);
        setNotesStatus("Saved");
      } else {
        exitEditMode(cue, index);
        setNotesStatus("Saved");
      }
    } catch (err) {
      setNotesStatus("Save failed");
      console.error(err);
    } finally {
      if (btn) btn.disabled = false;
    }
  }

  async function restoreCueOriginal(cue, index) {
    const seg = segments[index];
    if (!seg || !currentLessonId) return;
    const btn = cue.querySelector(".cue-restore");
    if (btn) btn.disabled = true;
    setNotesStatus("Saving…");
    try {
      const res = await fetch(api("/transcript-edits"), {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ segment_id: seg.id, restore: true }),
      });
      const data = await res.json();
      if (!res.ok || !data.ok) throw new Error(data.error || "restore failed");
      applySegmentEditResult(index, data);
      exitEditMode(cue, index);
      setNotesStatus("Saved");
    } catch (err) {
      setNotesStatus("Save failed");
      console.error(err);
    } finally {
      if (btn) btn.disabled = false;
    }
  }

  function updateGenAllZhButton() {
    if (!btnGenAllZh) return;
    btnGenAllZh.hidden = true; // no batch generate — per-sentence only
  }

  const zhPendingIds = new Set();

  function syncCueZhUi(cue, sid) {
    const btn = cue.querySelector(".cue-zh-btn");
    const retry = cue.querySelector(".cue-zh-retry");
    const box = cue.querySelector(".cue-zh");
    if (!btn || !box) return;
    const key = String(sid);
    const zh = translationsById[key] || "";
    const open = zhVisibleIds.has(key);
    const pending = zhPendingIds.has(key);

    if (pending) {
      btn.disabled = true;
      btn.textContent = "翻译中…";
      btn.title = "正在用本地 Qwen 翻译";
      btn.classList.remove("cue-zh-missing");
      if (retry) retry.hidden = true;
      box.textContent = "翻译中…";
      box.hidden = false;
      return;
    }

    btn.disabled = false;
    if (!zh) {
      btn.textContent = "中文";
      btn.title = "用本地 Qwen 翻译本句";
      btn.classList.add("cue-zh-missing");
      if (retry) retry.hidden = true;
      if (open) {
        // open with no zh only happens for error placeholders
        box.hidden = false;
      } else {
        box.hidden = true;
        box.textContent = "";
      }
      return;
    }
    btn.classList.remove("cue-zh-missing");
    btn.textContent = open ? "隐藏" : "中文";
    btn.title = open ? "隐藏中文" : "显示中文";
    if (retry) {
      retry.hidden = !open;
      retry.removeAttribute("aria-hidden");
      retry.tabIndex = 0;
      retry.title = "用本地 Qwen 重新翻译本句";
    }
    box.textContent = zh;
    box.hidden = !open;
  }

  async function requestCueZh(cue, sid, index, { force = false } = {}) {
    const key = String(sid);
    if (!currentLessonId || zhPendingIds.has(key)) return;
    const seg = segments[index];
    if (!seg) return;
    const text = plainTranscriptForTranslate(seg, cue);
    console.log(
      "[ZH translate frontend] segment_id=",
      sid,
      "source length=",
      text.length,
      "complete source text=",
      text
    );
    if (!text) {
      setNotesStatus("没有可翻译的英文");
      return;
    }

    zhPendingIds.add(key);
    zhVisibleIds.add(key);
    syncCueZhUi(cue, sid);
    setNotesStatus("翻译中…");

    try {
      const res = await fetch(api("/translations/translate"), {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          segment_id: Number(sid),
          text,
          force: !!force,
        }),
      });
      let data = {};
      try {
        data = await res.json();
      } catch (_) {
        data = {};
      }
      if (!res.ok || !data.ok) {
        const err =
          (data && data.error) ||
          (res.status === 503 ? "本地翻译暂不可用" : "翻译失败，请重试");
        const box = cue.querySelector(".cue-zh");
        if (box) {
          box.textContent = err;
          box.hidden = false;
        }
        zhVisibleIds.add(key);
        setNotesStatus(err);
        return;
      }
      const zh = String(data.text_zh || "").trim();
      console.log(
        "[ZH translate] result segment_id=",
        sid,
        "source_len=",
        data.source_text_length,
        "zh_len=",
        zh.length,
        "zh=",
        zh
      );
      if (!zh) {
        setNotesStatus("翻译结果为空，请重试");
        return;
      }
      translationsById[key] = zh;
      zhVisibleIds.add(key);
      setNotesStatus(data.cached ? "" : "已翻译");
    } catch (err) {
      console.error(err);
      const msg = "本地翻译暂不可用";
      const box = cue.querySelector(".cue-zh");
      if (box) {
        box.textContent = msg;
        box.hidden = false;
      }
      zhVisibleIds.add(key);
      setNotesStatus(msg);
    } finally {
      zhPendingIds.delete(key);
      syncCueZhUi(cue, sid);
    }
  }

  function toggleCueZh(cue, sid, index) {
    const key = String(sid);
    const zh = translationsById[key] || "";
    if (zhPendingIds.has(key)) return;

    if (zh) {
      if (zhVisibleIds.has(key)) zhVisibleIds.delete(key);
      else zhVisibleIds.add(key);
      syncCueZhUi(cue, sid);
      setNotesStatus("");
      return;
    }

    // No saved Chinese → translate this sentence only
    requestCueZh(cue, sid, index, { force: false });
  }

  function displaySegNum(seg, index) {
    if (seg && seg.display_index != null) return Number(seg.display_index);
    return (index != null ? index : 0) + 1;
  }

  function syncUndoMergeButton() {
    if (!btnUndoMerge) return;
    btnUndoMerge.hidden = !canUndoMerge;
  }

  function applySidecarPayload(data) {
    if (Array.isArray(data.notes)) {
      notesById = {};
      data.notes.forEach((n) => {
        if (n && n.segment_id != null) {
          notesById[String(n.segment_id)] = n.note_html || "";
        }
      });
    }
    if (Array.isArray(data.translations)) {
      translationsById = {};
      zhVisibleIds = new Set();
      data.translations.forEach((t) => {
        if (t && t.segment_id != null && t.text_zh) {
          translationsById[String(t.segment_id)] = String(t.text_zh);
        }
      });
    }
    if (Array.isArray(data.pages)) {
      handwritingById = {};
      dirtyHandIds = new Set();
      data.pages.forEach((p) => {
        if (p && p.segment_id != null && Array.isArray(p.strokes) && p.strokes.length) {
          handwritingById[String(p.segment_id)] = {
            width: Number(p.width) || 1,
            height: Number(p.height) || 1,
            strokes: p.strokes,
          };
        }
      });
    }
  }

  async function mergeWithNext(index) {
    const seg = segments[index];
    if (!seg || !currentLessonId) return;
    if (index >= segments.length - 1) return;
    const next = segments[index + 1];
    const n1 = displaySegNum(seg, index);
    const n2 = displaySegNum(next, index + 1);
    if (!window.confirm(`确定把第 ${n1} 句和第 ${n2} 句合并吗？`)) return;

    await flushNotesNow();
    await flushHandwritingNow();
    setNotesStatus("正在合并…");
    try {
      const res = await fetch(api("/segments/merge"), {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ segment_id: Number(seg.id) }),
      });
      let data = {};
      try {
        data = await res.json();
      } catch (_) {
        data = {};
      }
      if (!res.ok || !data.ok) {
        const err = (data && data.error) || "合并失败";
        setNotesStatus(err);
        window.alert(err);
        return;
      }
      const keepId = Number(data.keep_id);
      segments = data.segments || [];
      rememberWhisperWords(segments);
      canUndoMerge = !!data.can_undo_merge;
      applySidecarPayload(data);
      syncUndoMergeButton();
      renderStudyRows();
      const newIndex = segments.findIndex((s) => Number(s.id) === keepId);
      if (newIndex >= 0) selectSegment(newIndex, { autoplay: false });
      else {
        currentIndex = -1;
        updateRangeInfo();
      }
      const zhNeed = data.zh_cleared
        ? " · 中文已清除，可点「中文」重新翻译"
        : "";
      setNotesStatus(`已合并第 ${n1} / ${n2} 句${zhNeed}`);
    } catch (err) {
      console.error(err);
      setNotesStatus("合并失败");
    }
  }

  async function undoLastMerge() {
    if (!currentLessonId || !canUndoMerge) return;
    if (!window.confirm("撤销最近一次合并？")) return;
    await flushNotesNow();
    await flushHandwritingNow();
    setNotesStatus("正在撤销合并…");
    try {
      const res = await fetch(api("/segments/merge-undo"), {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: "{}",
      });
      let data = {};
      try {
        data = await res.json();
      } catch (_) {
        data = {};
      }
      if (!res.ok || !data.ok) {
        const err = (data && data.error) || "撤销失败";
        setNotesStatus(err);
        return;
      }
      const keepId = Number(data.keep_id);
      segments = data.segments || [];
      rememberWhisperWords(segments);
      canUndoMerge = !!data.can_undo_merge;
      applySidecarPayload(data);
      syncUndoMergeButton();
      renderStudyRows();
      const newIndex = segments.findIndex((s) => Number(s.id) === keepId);
      if (newIndex >= 0) selectSegment(newIndex, { autoplay: false });
      setNotesStatus("已撤销合并");
    } catch (err) {
      console.error(err);
      setNotesStatus("撤销失败");
    }
  }

  btnGenAllZh?.addEventListener("click", (e) => {
    e.stopPropagation();
    setNotesStatus("请点击单句「中文」按需翻译（不支持整课批量）");
  });

  btnUndoMerge?.addEventListener("click", (e) => {
    e.stopPropagation();
    undoLastMerge();
  });

  btnNewDrill?.addEventListener("click", async () => {
    try {
      const res = await fetch("/api/drills", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: "{}",
      });
      const data = await res.json();
      if (!res.ok || !data.ok) throw new Error(data.error || "创建失败");
      await refreshDrills();
      if (data.drill?.id) openDrill(data.drill.id);
    } catch (err) {
      alert(String(err.message || err));
    }
  });

  btnAddToDrill?.addEventListener("click", (e) => {
    e.stopPropagation();
    openDrillAddModal();
  });
  document.getElementById("btnCloseDrillModal")?.addEventListener("click", closeDrillModal);
  document.getElementById("btnCancelDrillModal")?.addEventListener("click", closeDrillModal);
  document.getElementById("btnConfirmDrillAdd")?.addEventListener("click", confirmDrillAdd);

  function renderStudyRows() {
    studyRows.innerHTML = "";
    suppressNotesInput = true;
    editingIndex = -1;
    segments.forEach((seg, index) => {
      if (seg.original_text == null) seg.original_text = seg.text;
      const sid = String(seg.id);
      const displayN = displaySegNum(seg, index);
      const row = document.createElement("div");
      row.className = "study-row";
      row.dataset.index = String(index);
      row.dataset.segmentId = sid;

      const cue = document.createElement("div");
      cue.className = "cue-cell";
      const isLast = index >= segments.length - 1;
      cue.innerHTML = `
        <div class="cue-id">
          ${
            drillMode
              ? ""
              : `<label class="drill-pick" title="勾选后加入精听精练"><input type="checkbox" class="drill-pick-cb" /></label>`
          }
          <span class="cue-num-en">Sentence ${displayN}</span>
          <span class="cue-num">第 ${displayN} 句</span>
          <span class="edited-mark" title="Edited" hidden>✎</span>
        </div>
        <div class="cue-body">
          <div class="cue-top">
            <div class="cue-time">${fmtLearner(seg.start)} → ${fmtLearner(seg.end)}${
              drillMode && seg.source_label
                ? `<span class="cue-source"> · ${escapeHtml(seg.source_label)}</span>`
                : ""
            }</div>
            <div class="cue-top-actions">
              <button type="button" class="cue-edit-btn" title="Edit transcript" ${drillMode ? "hidden" : ""}>Edit</button>
              <button type="button" class="cue-merge-btn" title="合并下一句" ${
                drillMode || isLast ? "disabled hidden" : ""
              }>合并下一句</button>
            </div>
          </div>
          <div class="cue-text"></div>
          <div class="cue-zh-tools">
            <button type="button" class="cue-zh-btn" title="Show / hide Chinese">中文</button>
            <button type="button" class="cue-zh-retry" hidden title="重新翻译本句">重新翻译</button>
          </div>
          <div class="cue-zh" hidden></div>
          <div class="cue-edit-area" contenteditable="true" spellcheck="true" hidden></div>
          <div class="cue-edit-actions" hidden>
            <button type="button" class="btn cue-save">Save</button>
            <button type="button" class="btn btn-text cue-cancel">Cancel</button>
            <button type="button" class="btn btn-text cue-restore">Restore Original</button>
          </div>
        </div>`;
      const textEl = cue.querySelector(".cue-text");
      setCueDisplay(textEl, seg);
      updateEditedMark(cue, seg);
      syncCueZhUi(cue, sid);

      const pickCb = cue.querySelector(".drill-pick-cb");
      if (pickCb) {
        pickCb.checked = drillPickIds.has(Number(sid));
        pickCb.addEventListener("click", (e) => e.stopPropagation());
        pickCb.addEventListener("change", (e) => {
          e.stopPropagation();
          toggleDrillPick(sid, { force: !!pickCb.checked });
        });
      }
      if (drillPickIds.has(Number(sid))) row.classList.add("drill-picked");

      cue.addEventListener("click", (e) => {
        if (cue.classList.contains("is-editing")) return;
        if (e.target.closest(".cue-edit-btn")) return;
        if (e.target.closest(".cue-merge-btn")) return;
        if (e.target.closest(".cue-zh-btn")) return;
        if (e.target.closest(".cue-zh-retry")) return;
        if (e.target.closest(".drill-pick")) return;
        // Drag-selecting text inside cue should not jump the video.
        if (cuePointerDown && cuePointerDown.dragged) {
          cuePointerDown = null;
          return;
        }
        const sel = window.getSelection();
        if (sel && !sel.isCollapsed && cue.contains(sel.anchorNode)) {
          return;
        }
        selectSegment(index, { autoplay: true });
      });

      cue.addEventListener("mousedown", (e) => {
        if (cue.classList.contains("is-editing")) return;
        if (e.target.closest("button")) return;
        cuePointerDown = { x: e.clientX, y: e.clientY, dragged: false };
      });
      cue.addEventListener("mousemove", (e) => {
        if (!cuePointerDown || cuePointerDown.dragged) return;
        const dx = Math.abs(e.clientX - cuePointerDown.x);
        const dy = Math.abs(e.clientY - cuePointerDown.y);
        if (dx > 4 || dy > 4) cuePointerDown.dragged = true;
      });
      cue.addEventListener("mouseup", () => {
        // Keep flag until click handler runs; clear shortly after.
        if (cuePointerDown && !cuePointerDown.dragged) cuePointerDown = null;
        else if (cuePointerDown) {
          setTimeout(() => {
            cuePointerDown = null;
          }, 0);
        }
      });

      cue.querySelector(".cue-zh-btn").addEventListener("click", (e) => {
        e.stopPropagation();
        toggleCueZh(cue, sid, index);
      });
      cue.querySelector(".cue-zh-retry").addEventListener("click", (e) => {
        e.stopPropagation();
        requestCueZh(cue, sid, index, { force: true });
      });

      cue.querySelector(".cue-edit-btn").addEventListener("click", (e) => {
        e.stopPropagation();
        enterEditMode(cue, index);
      });

      const mergeBtn = cue.querySelector(".cue-merge-btn");
      if (mergeBtn) {
        mergeBtn.addEventListener("click", (e) => {
          e.stopPropagation();
          mergeWithNext(index);
        });
      }

      textEl.addEventListener("dblclick", (e) => {
        e.stopPropagation();
        enterEditMode(cue, index);
      });

      cue.querySelector(".cue-save").addEventListener("click", (e) => {
        e.stopPropagation();
        saveCueEdit(cue, index, { keepEditing: false });
      });
      cue.querySelector(".cue-cancel").addEventListener("click", (e) => {
        e.stopPropagation();
        if (cueSaveTimer) {
          clearTimeout(cueSaveTimer);
          cueSaveTimer = null;
        }
        exitEditMode(cue, index);
      });
      cue.querySelector(".cue-restore").addEventListener("click", (e) => {
        e.stopPropagation();
        restoreCueOriginal(cue, index);
      });
      const editArea = cue.querySelector(".cue-edit-area");
      editArea.addEventListener("click", (e) => e.stopPropagation());
      editArea.addEventListener("mousedown", (e) => e.stopPropagation());
      editArea.addEventListener("focus", () => {
        activeCueEdit = editArea;
      });
      editArea.addEventListener("mouseup", () => captureCueSelection());
      editArea.addEventListener("keyup", () => captureCueSelection());
      editArea.addEventListener("input", () => {
        captureCueSelection();
        scheduleCueEditSave(editArea);
      });
      editArea.addEventListener("keydown", (e) => {
        e.stopPropagation();
        if (e.key === "Escape") {
          e.preventDefault();
          if (cueSaveTimer) {
            clearTimeout(cueSaveTimer);
            cueSaveTimer = null;
          }
          exitEditMode(cue, index);
        } else if ((e.metaKey || e.ctrlKey) && e.key === "Enter") {
          e.preventDefault();
          saveCueEdit(cue, index, { keepEditing: false });
        }
      });

      const pane = document.createElement("div");
      pane.className = "note-pane";
      pane.dataset.segmentId = sid;

      const note = document.createElement("div");
      note.className = "note-cell";
      note.contentEditable = "true";
      note.spellcheck = true;
      note.dataset.segmentId = sid;
      note.dataset.placeholder = "Add notes...";
      note.innerHTML = notesById[sid] || "";
      syncNoteEmptyClass(note);

      const ink = document.createElement("canvas");
      ink.className = "note-ink";
      ink.hidden = true;
      ink.setAttribute("aria-hidden", "true");

      note.addEventListener("focus", () => {
        activeNoteCell = note;
      });
      note.addEventListener("input", () => {
        syncNoteEmptyClass(note);
        notesById[sid] = note.innerHTML;
        scheduleNoteSave(sid);
      });
      note.addEventListener("blur", () => {
        if (isNoteEmptyHtml(note.innerHTML)) {
          note.innerHTML = "";
          syncNoteEmptyClass(note);
          notesById[sid] = "";
        }
        flushNotesNow();
      });

      pane.appendChild(note);
      pane.appendChild(ink);
      bindInkCanvas(ink, pane, sid);

      row.appendChild(cue);
      const gutter = document.createElement("div");
      gutter.className = "row-gutter";
      gutter.setAttribute("aria-hidden", "true");
      row.appendChild(gutter);
      row.appendChild(pane);
      studyRows.appendChild(row);
    });
    suppressNotesInput = false;
    clearActiveWord();
    highlightActive();
    syncInkCanvases();
    syncUndoMergeButton();
    syncDrillPickUi();
    // Keep study column widths after re-render if user resized
    if (studyHead?.style.gridTemplateColumns) {
      const template = studyHead.style.gridTemplateColumns;
      studyRows.querySelectorAll(".study-row").forEach((row) => {
        row.style.gridTemplateColumns = template;
      });
    }
  }

  function highlightActive() {
    studyRows.querySelectorAll(".study-row").forEach((el, i) => {
      el.classList.toggle("active", i === currentIndex);
    });
    const active = studyRows.querySelector(".study-row.active");
    if (active) active.scrollIntoView({ block: "center", behavior: "smooth" });
    syncInkCanvases();
    try {
      updateActiveWord(video?.currentTime ?? 0);
    } catch (_) {
      /* video may be unbound during library view */
    }
  }

  function clearAbRepeat() {
    abPointA = null;
    abPointB = null;
    abLooping = false;
    updateAbRepeatButton();
  }

  function updateAbRepeatButton() {
    if (!btnAbRepeat) return;
    const en = btnAbRepeat.querySelector(".btn-en");
    const zh = btnAbRepeat.querySelector(".btn-zh");
    const hasA = abPointA != null;
    const hasB = abPointB != null;
    const active = hasA && hasB && abLooping;
    btnAbRepeat.setAttribute("aria-pressed", active ? "true" : "false");
    btnAbRepeat.classList.toggle("active", active);
    btnAbRepeat.classList.toggle("ab-pending", hasA && !hasB);
    if (!hasA) {
      if (en) en.textContent = "A-B";
      if (zh) zh.textContent = "AB复读";
      btnAbRepeat.title = "点一下设 A，再点设 B 并循环；再点清除。适合长句听写。";
    } else if (!hasB) {
      if (en) en.textContent = `A ${fmtShort(abPointA)}`;
      if (zh) zh.textContent = "再点设B";
      btnAbRepeat.title = `A 已设在 ${fmtLearner(abPointA)} · 再点当前位置设 B`;
    } else {
      if (en) en.textContent = "AB On";
      if (zh) zh.textContent = "AB循环中";
      btnAbRepeat.title = `${fmtLearner(abPointA)} → ${fmtLearner(abPointB)} · 再点清除`;
    }
  }

  function cycleAbRepeat() {
    if (!video) return;
    const t = Number(video.currentTime) || 0;
    if (abPointA == null) {
      abPointA = t;
      abPointB = null;
      abLooping = false;
      setNotesStatus(`A 已设 · ${fmtLearner(abPointA)} · 再点设 B`);
    } else if (abPointB == null) {
      let a = abPointA;
      let b = t;
      if (Math.abs(b - a) < 0.25) {
        setNotesStatus("A、B 太近，请再播远一点再点");
        return;
      }
      if (b < a) {
        const tmp = a;
        a = b;
        b = tmp;
      }
      abPointA = a;
      abPointB = b;
      abLooping = true;
      // AB 复读优先于单句/包内循环
      if (looping) {
        looping = false;
        updateLoopButton();
      }
      if (mediaLooping) {
        mediaLooping = false;
        updateLoopMediaButton();
      }
      video.currentTime = abPointA;
      updateActiveWord(abPointA);
      video.play().catch(() => {});
      setNotesStatus(`AB 复读 ${fmtLearner(abPointA)} → ${fmtLearner(abPointB)}`);
    } else {
      clearAbRepeat();
      setNotesStatus("已清除 AB 复读");
      setTimeout(() => {
        if (notesStatus?.textContent === "已清除 AB 复读") setNotesStatus("");
      }, 1400);
    }
    updateAbRepeatButton();
    updateRangeInfo();
  }

  function updateLoopButton() {
    btnLoop.setAttribute("aria-pressed", looping ? "true" : "false");
    const en = btnLoop.querySelector(".btn-en");
    const zh = btnLoop.querySelector(".btn-zh");
    if (en) en.textContent = looping ? "Loop On" : "Loop Off";
    if (zh) zh.textContent = looping ? "循环开" : "单句循环";
    btnLoop.classList.toggle("active", looping);
  }

  function onMediaEnded() {
    if (abLooping && abPointA != null) {
      try {
        video.currentTime = abPointA;
        video.play().catch(() => {});
      } catch (_) {}
      return;
    }
    if (!mediaLooping || looping) return;
    try {
      if (drillMode && segments.length) {
        selectSegment(0, { autoplay: true });
        return;
      }
      video.currentTime = 0;
      video.play().catch(() => {});
    } catch (_) {}
  }

  function updateCCButton() {
    btnCC.setAttribute("aria-pressed", ccOn ? "true" : "false");
    btnCC.classList.toggle("active", ccOn);
  }

  function updateRangeInfo() {
    if (abLooping && abPointA != null && abPointB != null) {
      rangeInfo.textContent = `AB 复读 · ${fmtLearner(abPointA)} → ${fmtLearner(abPointB)} · 再点 AB 清除`;
      return;
    }
    if (abPointA != null && abPointB == null) {
      rangeInfo.textContent = `A 已设 ${fmtLearner(abPointA)} · 播到要停的地方再点 AB 设 B`;
      return;
    }
    if (currentIndex < 0) {
      rangeInfo.textContent = "点选一句开始精听 · Select a line";
      return;
    }
    const seg = segments[currentIndex];
    const { start, end } = computeRange(seg);
    const padLabel = `前后缓冲 −${padBefore.toFixed(1)} / +${padAfter.toFixed(1)}s`;
    rangeInfo.textContent = `第 ${displaySegNum(seg, currentIndex)} 句 · ${fmtLearner(start)} → ${fmtLearner(end)} · ${padLabel}`;
  }

  function updatePlayButton() {
    const en = btnPlay.querySelector(".btn-en");
    const zh = btnPlay.querySelector(".btn-zh");
    const paused = video.paused;
    if (en) en.textContent = paused ? "Play" : "Pause";
    if (zh) zh.textContent = paused ? "播放" : "暂停";
  }

  function updateTimeLabel() {
    timeLabel.textContent = `${fmtShort(video.currentTime || 0)} / ${fmtShort(
      Number.isFinite(video.duration) ? video.duration : 0
    )}`;
  }

  function applyLoopWindow() {
    if (currentIndex < 0) return;
    const range = computeRange(segments[currentIndex]);
    loopStart = range.start;
    loopEnd = range.end;
    updateRangeInfo();
  }

  function selectSegment(index, { autoplay = true } = {}) {
    if (index < 0 || index >= segments.length) return;
    // Save in-progress ink before switching notes
    commitActiveStroke();
    if (abPointA != null || abPointB != null) {
      clearAbRepeat();
    }
    currentIndex = index;
    applyLoopWindow();
    highlightActive();

    const seg = segments[index];
    const jump = () => {
      video.currentTime = loopStart;
      updateActiveWord(loopStart);
      if (autoplay) {
        video.play().catch(() => {});
      }
      updatePlayButton();
    };

    const afterMedia = () => {
      if (video.readyState >= 1) jump();
      else video.addEventListener("loadedmetadata", jump, { once: true });
    };

    if (drillMode && seg?.lesson_id && seg.lesson_id !== currentLessonId) {
      switchDrillMedia(seg.lesson_id, seg.media_kind).then(afterMedia);
    } else {
      afterMedia();
    }

    // Main → second-screen board: flush then sync segment (one-way)
    flushHandwritingNow().then(() => notifyBoardFocus());
  }

  function indexAtTime(t) {
    for (let i = 0; i < segments.length; i++) {
      if (t >= segments[i].start && t < segments[i].end) return i;
    }
    return -1;
  }

  function setupCaptions() {
    if (!video || video.tagName !== "VIDEO") return;
    video.querySelectorAll("track").forEach((t) => t.remove());
    if (!segments.length) return;
    const lines = ["WEBVTT", ""];
    segments.forEach((seg) => {
      lines.push(`${toVtt(seg.start)} --> ${toVtt(seg.end)}`);
      lines.push(seg.text);
      lines.push("");
    });
    const blob = new Blob([lines.join("\n")], { type: "text/vtt" });
    const url = URL.createObjectURL(blob);
    const trackEl = document.createElement("track");
    trackEl.kind = "subtitles";
    trackEl.label = "English";
    trackEl.srclang = "en";
    trackEl.src = url;
    video.appendChild(trackEl);
    const apply = () => {
      textTrack = trackEl.track;
      if (textTrack) textTrack.mode = ccOn ? "showing" : "hidden";
    };
    trackEl.addEventListener("load", apply);
    setTimeout(apply, 50);
  }

  function toVtt(sec) {
    const h = Math.floor(sec / 3600);
    const m = Math.floor((sec % 3600) / 60);
    const s = sec % 60;
    return `${String(h).padStart(2, "0")}:${String(m).padStart(2, "0")}:${s
      .toFixed(3)
      .padStart(6, "0")}`;
  }

  function onMediaTimeUpdate() {
    updateTimeLabel();
    syncAudioSeek();
    // A-B 听写复读优先
    if (abLooping && abPointA != null && abPointB != null) {
      if (video.currentTime >= abPointB - 0.04) {
        video.currentTime = abPointA;
        updateActiveWord(abPointA);
        return;
      }
      updateActiveWord(video.currentTime);
      return;
    }
    if (looping && currentIndex >= 0 && video.currentTime >= loopEnd - 0.04) {
      video.currentTime = loopStart;
      updateActiveWord(loopStart);
      return;
    }
    // 精听精练 + 包内循环：播完当前句 → 下一句；最后一句 → 回到第一句
    if (drillMode && mediaLooping && !looping && currentIndex >= 0 && segments.length) {
      const seg = segments[currentIndex];
      const { end } = computeRange(seg);
      if (video.currentTime >= end - 0.04) {
        const next = (currentIndex + 1) % segments.length;
        selectSegment(next, { autoplay: true });
        return;
      }
      updateActiveWord(video.currentTime);
      return;
    }
    if (!looping) {
      const idx = indexAtTime(video.currentTime);
      if (idx >= 0 && idx !== currentIndex) {
        currentIndex = idx;
        applyLoopWindow();
        highlightActive();
        return;
      }
    }
    updateActiveWord(video.currentTime);
  }

  function onMediaPlayPause() {
    updatePlayButton();
  }

  videoEl.addEventListener("timeupdate", onMediaTimeUpdate);
  audioEl.addEventListener("timeupdate", onMediaTimeUpdate);
  videoEl.addEventListener("seeked", () => updateActiveWord(video.currentTime));
  audioEl.addEventListener("seeked", () => updateActiveWord(video.currentTime));
  videoEl.addEventListener("play", onMediaPlayPause);
  audioEl.addEventListener("play", onMediaPlayPause);
  videoEl.addEventListener("pause", onMediaPlayPause);
  audioEl.addEventListener("pause", onMediaPlayPause);
  videoEl.addEventListener("ended", onMediaEnded);
  audioEl.addEventListener("ended", onMediaEnded);

  audioSeek?.addEventListener("input", () => {
    if (lessonMediaKind !== "audio" || !video) return;
    const dur = Number.isFinite(video.duration) && video.duration > 0 ? video.duration : 0;
    if (!dur) return;
    video.currentTime = (Number(audioSeek.value) / 1000) * dur;
    updateTimeLabel();
    updateActiveWord(video.currentTime);
  });

  document.getElementById("btnBold").addEventListener("mousedown", (e) => e.preventDefault());
  document.getElementById("btnRed").addEventListener("mousedown", (e) => e.preventDefault());
  document.getElementById("btnHighlight").addEventListener("mousedown", (e) => e.preventDefault());
  document.getElementById("btnClearFmt").addEventListener("mousedown", (e) => e.preventDefault());
  document.getElementById("btnBold").addEventListener("click", () => applyFormat("bold"));
  document.getElementById("btnRed").addEventListener("click", () => applyFormat("red"));
  document.getElementById("btnHighlight").addEventListener("click", () => applyFormat("highlight"));
  document.getElementById("btnClearFmt").addEventListener("click", () => applyFormat("clear"));

  btnHandwrite?.addEventListener("click", () => {
    if (!currentLessonId) return;
    if (currentIndex < 0 && segments.length) selectSegment(0, { autoplay: false });
    setHandwriteMode(!handwriteMode);
    setNotesStatus(handwriteMode ? "Handwrite on · 手写开" : "");
  });
  btnInkPen?.addEventListener("click", () => setInkTool("pen"));
  btnInkEraser?.addEventListener("click", () => setInkTool("eraser"));
  btnInkClear?.addEventListener("click", () => {
    if (!handwriteMode) return;
    clearActiveInk();
  });
  btnInkThin?.addEventListener("click", () => setInkSize("thin"));
  btnInkMid?.addEventListener("click", () => setInkSize("mid"));
  btnInkThick?.addEventListener("click", () => setInkSize("thick"));
  btnBoardWindow?.addEventListener("click", () => openBoardWindow());
  window.addEventListener("resize", () => {
    if (trainerView?.hidden) return;
    syncInkCanvases();
  });

  ["btnCueBold", "btnCueRed", "btnCueBlue", "btnCueUnderline", "btnCueClearFmt"].forEach((id) => {
    const el = document.getElementById(id);
    if (!el) return;
    el.addEventListener("mousedown", (e) => e.preventDefault());
  });
  document.getElementById("btnCueBold")?.addEventListener("click", () => applyFormat("bold"));
  document.getElementById("btnCueRed")?.addEventListener("click", () => applyFormat("red"));
  document.getElementById("btnCueBlue")?.addEventListener("click", () => applyFormat("blue"));
  document.getElementById("btnCueUnderline")?.addEventListener("click", () => applyFormat("underline"));
  document.getElementById("btnCueClearFmt")?.addEventListener("click", () => applyFormat("clear"));

  document.addEventListener("selectionchange", () => {
    if (activeCueEdit && document.activeElement === activeCueEdit) {
      captureCueSelection();
    }
  });

  document.getElementById("btnAddLesson").addEventListener("click", openAddModal);
  document.getElementById("btnAddLessonTop")?.addEventListener("click", openAddModal);

  function closeExportMenu() {
    if (!exportMenu || !btnExportTranscript) return;
    exportMenu.hidden = true;
    btnExportTranscript.setAttribute("aria-expanded", "false");
  }

  function toggleExportMenu() {
    if (!exportMenu || !btnExportTranscript) return;
    if (!currentLessonId && !(drillMode && currentDrillId)) return;
    const open = exportMenu.hidden;
    exportMenu.hidden = !open;
    btnExportTranscript.setAttribute("aria-expanded", open ? "true" : "false");
  }

  async function flushPendingEditsForExport() {
    // Persist in-progress Transcript edit before generating Word/SRT/etc.
    if (editingIndex >= 0) {
      const cue = studyRows.querySelector(
        `.study-row[data-index="${editingIndex}"] .cue-cell`
      );
      if (cue) {
        await saveCueEdit(cue, editingIndex);
      }
    }
    // Persist dirty Notes (including the focused cell)
    if (activeNoteCell?.dataset?.segmentId) {
      const sid = String(activeNoteCell.dataset.segmentId);
      notesById[sid] = activeNoteCell.innerHTML;
      dirtyNoteIds.add(sid);
    }
    await flushNotesNow();
  }

  async function downloadExport(format) {
    const inDrill = !!(drillMode && currentDrillId);
    if ((!currentLessonId && !inDrill) || !format) return;
    closeExportMenu();
    setNotesStatus("Preparing export…");
    try {
      if (!inDrill) {
        await flushPendingEditsForExport();
      }
      const url = inDrill
        ? `/api/drills/${encodeURIComponent(currentDrillId)}/export/${format}`
        : `/api/lessons/${encodeURIComponent(currentLessonId)}/export/${format}`;
      const res = await fetch(url);
      if (!res.ok) {
        let msg = `Export failed (${res.status})`;
        try {
          const data = await res.json();
          if (data?.error) msg = data.error;
        } catch (_) {
          /* ignore */
        }
        throw new Error(msg);
      }
      const blob = await res.blob();
      const cd = res.headers.get("Content-Disposition") || "";
      let filename = "";
      const mStar = /filename\*\s*=\s*UTF-8''([^;]+)/i.exec(cd);
      const mPlain = /filename\s*=\s*"([^"]+)"/i.exec(cd);
      if (mStar) {
        try {
          filename = decodeURIComponent(mStar[1].trim());
        } catch (_) {
          filename = mStar[1].trim();
        }
      } else if (mPlain) {
        filename = mPlain[1];
      }
      if (!filename) {
        filename =
          format === "docx"
            ? "lesson.docx"
            : format === "srt"
              ? "lesson.srt"
              : format === "txt"
                ? "lesson.txt"
                : "lesson.json";
      }
      const objectUrl = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = objectUrl;
      a.download = filename;
      document.body.appendChild(a);
      a.click();
      a.remove();
      URL.revokeObjectURL(objectUrl);
      setNotesStatus("Exported");
      setTimeout(() => {
        if (notesStatus.textContent === "Exported") setNotesStatus("");
      }, 1600);
    } catch (err) {
      console.error(err);
      setNotesStatus(String(err.message || err));
    }
  }

  function currentVisualQuery() {
    const params = new URLSearchParams();
    params.set("lesson", currentLessonId);
    params.set("continuous", "1");
    const cur = currentIndex >= 0 ? segments[currentIndex] : null;
    const first = segments[0];
    const last = segments.length ? segments[segments.length - 1] : null;
    const seg = cur && cur.id != null ? cur.id : first && first.id != null ? first.id : "";
    if (seg !== "") params.set("seg", String(seg));
    if (last && last.id != null) params.set("through", String(last.id));
    return { params, seg };
  }

  btnVisualMode?.addEventListener("click", (e) => {
    e.preventDefault();
    if (!currentLessonId) {
      setNotesStatus("先打开一个 lesson");
      console.log("[Visual Open] lesson= segment= url= window.open=skipped");
      return;
    }
    const { params, seg } = currentVisualQuery();
    const url = `/go-visual?${params.toString()}`;
    // Do not use "noopener": it makes window.open() return null, so we cannot
    // tell a real popup block from a successful open.
    const win = window.open(url, "_blank");
    console.log(
      `[Visual Open] lesson=${currentLessonId} segment=${seg} url=${url} base=same-origin:/go-visual window.open=${win ? "ok" : "null"}`
    );
    if (!win) {
      console.log("[Visual Open] popup blocked, falling back to location.href");
      window.location.href = url;
    }
  });
  btnExportTranscript?.addEventListener("click", (e) => {
    e.stopPropagation();
    toggleExportMenu();
  });
  exportMenu?.querySelectorAll(".export-item").forEach((btn) => {
    btn.addEventListener("click", (e) => {
      e.stopPropagation();
      downloadExport(btn.getAttribute("data-format"));
    });
  });
  document.addEventListener("click", (e) => {
    if (!exportMenu || exportMenu.hidden) return;
    const wrap = e.target.closest?.(".export-wrap");
    if (!wrap) closeExportMenu();
  });
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape") closeExportMenu();
  });

  document.getElementById("btnShowWorkouts")?.addEventListener("click", () => {
    showCategoriesHome();
  });
  document.getElementById("btnBackCategories")?.addEventListener("click", () => {
    showCategoriesHome();
  });
  document.getElementById("btnNewCategory")?.addEventListener("click", () => openCategoryModal("create"));
  document.getElementById("btnAddInCategory")?.addEventListener("click", openAddModal);
  document.getElementById("btnCloseCategoryModal")?.addEventListener("click", closeCategoryModal);
  document.getElementById("btnCancelCategoryModal")?.addEventListener("click", closeCategoryModal);
  document.getElementById("btnSaveCategory")?.addEventListener("click", saveCategoryModal);
  document.getElementById("btnCloseWorkoutEdit")?.addEventListener("click", closeWorkoutEdit);
  document.getElementById("btnCancelWorkoutEdit")?.addEventListener("click", closeWorkoutEdit);
  document.getElementById("btnSaveWorkoutEdit")?.addEventListener("click", saveWorkoutEdit);
  document.getElementById("btnCategoryMenu")?.addEventListener("click", (e) => {
    e.stopPropagation();
    const del = categoryMenu?.querySelector('[data-action="delete"]');
    if (del) del.hidden = currentCategoryId === "uncategorized";
    const open = !categoryMenu.hidden;
    closeAllMenus();
    categoryMenu.hidden = open;
  });
  categoryMenu?.addEventListener("click", (e) => e.stopPropagation());
  categoryMenu?.querySelector('[data-action="rename"]')?.addEventListener("click", () => {
    closeAllMenus();
    openCategoryModal("rename");
  });
  categoryMenu?.querySelector('[data-action="delete"]')?.addEventListener("click", () => {
    closeAllMenus();
    deleteCurrentCategory();
  });
  document.addEventListener("click", () => closeAllMenus());
  categoryNameInput?.addEventListener("keydown", (e) => {
    if (e.key === "Enter") saveCategoryModal();
  });

  document.getElementById("btnCloseModal").addEventListener("click", closeAddModal);
  document.getElementById("btnCancelImport").addEventListener("click", closeAddModal);
  document.getElementById("btnCancelUrlImport").addEventListener("click", () => {
    if (urlImportBusy && activeUrlJobId) cancelUrlImport();
    else closeAddModal();
  });
  document.getElementById("btnDoImport").addEventListener("click", createLesson);
  document.getElementById("btnDoUrlImport").addEventListener("click", startUrlImport);
  urlCookiesSelect?.addEventListener("change", syncUrlCookiesHint);
  syncUrlCookiesHint();
  // Load saved cookie preference from backend
  fetch("/api/import-url/tools")
    .then((r) => r.json())
    .then((tools) => {
      if (urlCookiesSelect && tools?.cookies_default) {
        const v = String(tools.cookies_default);
        if ([...urlCookiesSelect.options].some((o) => o.value === v)) {
          urlCookiesSelect.value = v === "file" || v === "none" || v === "auto" ? "auto" : v;
          // If pref is a browser, select it; else keep auto
          if (["chrome", "safari", "firefox", "edge", "brave", "chromium"].includes(v)) {
            urlCookiesSelect.value = v;
          } else {
            urlCookiesSelect.value = "auto";
          }
        }
      }
      syncUrlCookiesHint();
    })
    .catch(() => {});
  document.getElementById("tabUrl").addEventListener("click", () => setImportTab("url"));
  document.getElementById("tabLocal").addEventListener("click", () => setImportTab("local"));
  document.getElementById("tabReading")?.addEventListener("click", () => setImportTab("reading"));
  document.getElementById("tabFiles").addEventListener("click", () => setImportTab("files"));
  document.getElementById("btnChooseLocal").addEventListener("click", chooseLocalViaFinder);
  document.getElementById("btnDoLocalImport").addEventListener("click", startLocalImport);
  document.getElementById("btnChooseReading")?.addEventListener("click", chooseReadingViaFinder);
  document.getElementById("btnDoReadingImport")?.addEventListener("click", startReadingImport);
  localLanguageSelect?.addEventListener("change", updateLocalLanguageHint);
  updateLocalLanguageHint();
  document.getElementById("btnCancelLocalImport").addEventListener("click", () => {
    if (localImportBusy && activeLocalJobId) cancelLocalImport();
    else closeAddModal();
  });
  document.getElementById("btnCancelReadingImport")?.addEventListener("click", () => {
    if (readingImportBusy && activeReadingJobId) cancelReadingImport();
    else closeAddModal();
  });
  fileReading?.addEventListener("change", async () => {
    const f = fileReading.files && fileReading.files[0];
    if (!f) return;
    try {
      await uploadReadingFile(f);
    } catch (err) {
      if (readingImportMsg) {
        readingImportMsg.hidden = false;
        readingImportMsg.textContent = String(err.message || err);
      }
    } finally {
      fileReading.value = "";
    }
  });
  if (readingDropZone) {
    ["dragenter", "dragover"].forEach((ev) => {
      readingDropZone.addEventListener(ev, (e) => {
        e.preventDefault();
        readingDropZone.classList.add("dragover");
      });
    });
    readingDropZone.addEventListener("dragleave", () => {
      readingDropZone.classList.remove("dragover");
    });
    readingDropZone.addEventListener("drop", async (e) => {
      e.preventDefault();
      readingDropZone.classList.remove("dragover");
      const f = e.dataTransfer?.files?.[0];
      if (!f) return;
      try {
        await uploadReadingFile(f);
      } catch (err) {
        if (readingImportMsg) {
          readingImportMsg.hidden = false;
          readingImportMsg.textContent = String(err.message || err);
        }
      }
    });
  }
  fileLocalVideo?.addEventListener("change", () => {
    const f = fileLocalVideo.files && fileLocalVideo.files[0];
    if (f) stageLocalBrowserFile(f);
  });
  ["dragenter", "dragover"].forEach((ev) => {
    localDropZone?.addEventListener(ev, (e) => {
      e.preventDefault();
      localDropZone.classList.add("dragover");
    });
  });
  ["dragleave", "drop"].forEach((ev) => {
    localDropZone?.addEventListener(ev, (e) => {
      e.preventDefault();
      localDropZone.classList.remove("dragover");
    });
  });
  localDropZone?.addEventListener("drop", (e) => {
    const f = e.dataTransfer?.files?.[0];
    if (f) stageLocalBrowserFile(f);
  });
  document.getElementById("btnBackLibrary").addEventListener("click", () => showLibrary());
  videoUrlInput.addEventListener("keydown", (e) => {
    if (e.key === "Enter") {
      e.preventDefault();
      startUrlImport();
    }
  });

  fileVideo.addEventListener("change", () => setPending({ videoFile: fileVideo.files?.[0] }));
  fileSrt.addEventListener("change", () => setPending({ srtFile: fileSrt.files?.[0] }));
  fileSrtZh?.addEventListener("change", () => setPending({ srtZhFile: fileSrtZh.files?.[0] }));

  ["dragenter", "dragover"].forEach((ev) => {
    dropZone.addEventListener(ev, (e) => {
      e.preventDefault();
      dropZone.classList.add("dragover");
    });
  });
  ["dragleave", "drop"].forEach((ev) => {
    dropZone.addEventListener(ev, (e) => {
      e.preventDefault();
      dropZone.classList.remove("dragover");
    });
  });
  dropZone.addEventListener("drop", (e) => takeFiles(e.dataTransfer?.files));

  document.getElementById("btnPrev").addEventListener("click", () => {
    if (currentIndex < 0) selectSegment(0);
    else selectSegment(Math.max(0, currentIndex - 1));
  });
  document.getElementById("btnNext").addEventListener("click", () => {
    if (currentIndex < 0) selectSegment(0);
    else selectSegment(Math.min(segments.length - 1, currentIndex + 1));
  });
  btnPlay.addEventListener("click", () => {
    if (video.paused) {
      if (abLooping && abPointA != null && abPointB != null) {
        const t = video.currentTime;
        if (t < abPointA - 0.05 || t >= abPointB - 0.04) {
          video.currentTime = abPointA;
          updateActiveWord(abPointA);
        }
        video.play().catch(() => {});
      } else if (currentIndex < 0 && segments.length) {
        selectSegment(0, { autoplay: true });
      } else {
        video.play().catch(() => {});
      }
    } else video.pause();
    updatePlayButton();
  });
  btnLoop.addEventListener("click", () => {
    looping = !looping;
    if (looping && abLooping) clearAbRepeat();
    if (looping && drillMode && mediaLooping) {
      mediaLooping = false;
      updateLoopMediaButton();
    }
    updateLoopButton();
    if (looping && currentIndex < 0 && segments.length) selectSegment(0, { autoplay: true });
    else if (looping && currentIndex >= 0) {
      applyLoopWindow();
      video.currentTime = loopStart;
      video.play().catch(() => {});
    }
  });
  btnLoopMedia?.addEventListener("click", () => {
    mediaLooping = !mediaLooping;
    if (mediaLooping && abLooping) clearAbRepeat();
    // Pack loop and single-sentence loop conflict — prefer pack loop when enabled in drill.
    if (mediaLooping && drillMode && looping) {
      looping = false;
      updateLoopButton();
    }
    updateLoopMediaButton();
    if (mediaLooping && drillMode && segments.length) {
      if (currentIndex < 0) selectSegment(0, { autoplay: true });
      else {
        applyLoopWindow();
        video.play().catch(() => {});
      }
    }
  });
  btnAbRepeat?.addEventListener("click", () => {
    cycleAbRepeat();
  });
  document.getElementById("btnStartEarlier")?.addEventListener("click", () => {
    if (tryAdjustPad(0.5, 0)) {
      if (looping) video.currentTime = loopStart;
    }
  });
  document.getElementById("btnStartLater")?.addEventListener("click", () => {
    if (tryAdjustPad(-0.5, 0)) {
      if (looping) video.currentTime = loopStart;
    }
  });
  document.getElementById("btnEndEarlier")?.addEventListener("click", () => {
    tryAdjustPad(0, -0.5);
  });
  document.getElementById("btnEndLater")?.addEventListener("click", () => {
    tryAdjustPad(0, 0.5);
  });
  document.getElementById("btnResetPad").addEventListener("click", () => {
    padBefore = PAD_BEFORE0;
    padAfter = PAD_AFTER0;
    applyLoopWindow();
    showTrimHint("");
  });
  document.querySelectorAll(".rate").forEach((btn) => {
    btn.addEventListener("click", () => {
      video.playbackRate = Number(btn.dataset.rate);
      document.querySelectorAll(".rate").forEach((b) => b.classList.remove("active"));
      btn.classList.add("active");
    });
  });

  btnCC.addEventListener("click", () => {
    ccOn = !ccOn;
    updateCCButton();
    if (textTrack) textTrack.mode = ccOn ? "showing" : "hidden";
    else setupCaptions();
  });

  // --- Column resizers (Video | Transcript | Notes) ---
  function initColumnResizers() {
    if (!playerLayout || !resizeVideo || !resizeStudy) return;
    const MIN_LEFT = 260;
    const MIN_STUDY = 420;
    const MIN_CUE = 220;
    const MIN_NOTE = 180;

    function bindResizer(el, onMove) {
      el.addEventListener("pointerdown", (e) => {
        e.preventDefault();
        el.setPointerCapture(e.pointerId);
        const startX = e.clientX;
        const state = onMove.start();
        const move = (ev) => onMove.move(ev.clientX - startX, state);
        const up = () => {
          el.releasePointerCapture(e.pointerId);
          el.removeEventListener("pointermove", move);
          el.removeEventListener("pointerup", up);
          document.body.classList.remove("is-resizing");
          syncInkCanvases();
          syncNotesInkOffset();
        };
        document.body.classList.add("is-resizing");
        el.addEventListener("pointermove", move);
        el.addEventListener("pointerup", up);
      });
    }

    bindResizer(resizeVideo, {
      start() {
        const left = document.getElementById("leftPane");
        return { leftW: left.getBoundingClientRect().width, total: playerLayout.getBoundingClientRect().width };
      },
      move(dx, state) {
        let w = state.leftW + dx;
        w = Math.max(MIN_LEFT, Math.min(state.total - MIN_STUDY - 8, w));
        playerLayout.style.gridTemplateColumns = `${w}px 6px minmax(0, 1fr)`;
      },
    });

    bindResizer(resizeStudy, {
      start() {
        const cueLabel = studyHead.querySelector(".cue-col-label");
        return {
          cueW: cueLabel.getBoundingClientRect().width,
          studyW: document.getElementById("studyPane").getBoundingClientRect().width,
        };
      },
      move(dx, state) {
        let cueW = state.cueW + dx;
        cueW = Math.max(MIN_CUE, Math.min(state.studyW - MIN_NOTE - 8, cueW));
        const noteW = Math.max(MIN_NOTE, state.studyW - cueW - 6);
        const template = `${cueW}px 6px minmax(${MIN_NOTE}px, 1fr)`;
        studyHead.style.gridTemplateColumns = template;
        studyRows.querySelectorAll(".study-row").forEach((row) => {
          row.style.gridTemplateColumns = template;
        });
        // keep noteW referenced for lint silence / future persist
        void noteW;
      },
    });
  }
  initColumnResizers();

  (function initNotesInkOffset() {
    const inkRow = document.querySelector(".notes-tools-row-ink");
    syncNotesInkOffset();
    if (inkRow && typeof ResizeObserver !== "undefined") {
      new ResizeObserver(() => syncNotesInkOffset()).observe(inkRow);
    }
    window.addEventListener("resize", syncNotesInkOffset);
  })();

  document.addEventListener("keydown", (e) => {
    if (trainerView.hidden) return;
    if (e.target?.classList?.contains("note-cell") || e.target?.closest?.(".note-cell")) return;
    if (e.target?.closest?.(".cue-edit-area")) return;
    if (e.target.matches("input, textarea, [contenteditable='true']")) return;
    if (e.key === "ArrowDown" || e.key === "j") {
      e.preventDefault();
      document.getElementById("btnNext").click();
    } else if (e.key === "ArrowUp" || e.key === "k") {
      e.preventDefault();
      document.getElementById("btnPrev").click();
    } else if (e.key === " ") {
      e.preventDefault();
      btnPlay.click();
    } else if (e.key === "l" || e.key === "L") {
      btnLoop.click();
    }
  });

  window.addEventListener("beforeunload", () => {
    try {
      postToBoard({ type: "main-unloaded", lessonId: currentLessonId });
    } catch (_) {
      /* ignore */
    }
    if (!currentLessonId) return;
    if (dirtyNoteIds.size) {
      const updates = collectDirtyPayload();
      if (updates.length) {
        fetch(`/api/lessons/${encodeURIComponent(currentLessonId)}/notes`, {
          method: "PUT",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ notes: updates }),
          keepalive: true,
        }).catch(() => {});
      }
    }
    if (dirtyHandIds.size) {
      const pages = [];
      dirtyHandIds.forEach((sid) => {
        const page = handwritingById[sid] || emptyInkPage();
        pages.push({
          segment_id: Number(sid),
          width: page.width || 1,
          height: page.height || 1,
          strokes: page.strokes || [],
        });
      });
      if (pages.length) {
        fetch(`/api/lessons/${encodeURIComponent(currentLessonId)}/handwriting`, {
          method: "PUT",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ pages }),
          keepalive: true,
        }).catch(() => {});
      }
    }
  });

  async function boot() {
    try {
      await refreshCategories();
      const incoming = consumeImportQuery();
      const hash = parseLessonHash();
      if (incoming?.url) {
        openAddModal();
        videoUrlInput.value = incoming.url;
        if (incoming.title) urlTitleInput.value = incoming.title;
        if (incoming.auto) {
          // Real import — not a fake success toast
          startUrlImport();
        } else {
          videoUrlInput.focus();
        }
        return;
      }
      if (hash.lesson) await openLesson(hash.lesson);
      else if (hash.drill) await openDrill(hash.drill);
      else if (hash.category) await openCategory(hash.category, { skipHash: true });
      else showLibrary();
    } catch (err) {
      showLibrary(String(err.message || err));
    }
  }

  /** Dashboard / other apps: http://127.0.0.1:8765/?import_url=ENCODED[&title=][&auto=1] */
  function consumeImportQuery() {
    try {
      const params = new URLSearchParams(location.search);
      let raw = params.get("import_url") || params.get("url");
      const title = params.get("title") || "";
      const auto = params.get("auto") !== "0";
      if (!raw && location.hash.includes("import_url=")) {
        const hp = new URLSearchParams(location.hash.replace(/^#/, ""));
        raw = hp.get("import_url") || hp.get("url");
      }
      if (!raw) return null;
      const cleaned = decodeURIComponent(raw).trim();
      if (!/^https?:\/\//i.test(cleaned)) return null;
      // Keep library hash if any, drop import query so refresh won't re-import
      history.replaceState(null, "", location.pathname + (location.hash.startsWith("#lesson=") || location.hash.startsWith("#category=") ? location.hash : ""));
      return { url: cleaned, title: title.trim(), auto };
    } catch {
      return null;
    }
  }

  window.addEventListener("hashchange", () => {
    const hash = parseLessonHash();
    if (hash.lesson) openLesson(hash.lesson);
    else if (hash.drill) openDrill(hash.drill);
    else if (hash.category) openCategory(hash.category, { skipHash: true });
    else if (!libraryView.hidden) showCategoriesHome();
    else showLibrary();
  });

  boot();
})();
