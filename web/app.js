"use strict";
const $ = (id) => document.getElementById(id);
const langNames = { hi: "Hindi", mr: "Marathi", en: "English" };
const forms = { hi: ["तुम", "आप", "तू"], mr: ["तू", "तुम्ही"], en: [] };
const hints = {
  tea: "An old friend breaks a promise. Meera offers him tea. Should he hear the hurt in her voice?",
  card: "Meera knows about the wedding in episode 4. She only learns the venue in episode 5.",
  train:
    "The last train is gone. The next departure has no entry in the story notes.",
};
const pct = (n) => (n * 100).toFixed(1) + "%";
const cards = [0, 1].map((i) => {
  const c = $("take").content.firstElementChild.cloneNode(true);
  c.querySelector("small").textContent = "Take " + "AB"[i];
  c.querySelector("textarea").setAttribute("aria-label", "Take " + "AB"[i]);
  $("grid").append(c);
  return c;
});
let cases,
  review,
  version = 0;
function invalidate() {
  version++;
  review = null;
  $("editor").hidden = true;
  $("notes").value = "";
  $("pick").selectedIndex = 0;
  for (const c of cards) {
    c.querySelector("audio").pause();
    c.querySelector("section").hidden = true;
    c.querySelector(".tag").textContent = "";
  }
  $("status").textContent = "Edit the lines or run the example.";
}
function select() {
  invalidate();
  const id = $("scene").value,
    lang = $("language").value;
  const { scene: s, title } = cases.find((c) => c.id === id + "-" + lang);
  $("title").textContent = title;
  $("count").textContent = "SCENE 0" + ($("scene").selectedIndex + 1);
  $("hint").textContent = hints[id];
  $("episode").value = s.episode;
  $("known").value = JSON.stringify(s.known);
  $("usual").replaceChildren(
    new Option("Skip", ""),
    ...forms[lang].map((x) => new Option(x, x)),
  );
  $("usual").value = s.usual;
  cards.forEach((c, i) => {
    const box = c.querySelector("textarea");
    box.lang = lang;
    box.value = s.takes[i].line;
    $("facts" + i).value = s.takes[i].facts.join(", ");
  });
}
function render(c, r) {
  c.querySelector("section").hidden = false;
  c.querySelector(".tag").textContent =
    r.seconds.toFixed(1) + " s · " + r.synthesis_ms + " ms TTS";
  const a = c.querySelector("audio");
  a.src = "data:audio/wav;base64," + r.audio;
  const bars = r.peaks.map((p) => {
    const b = document.createElement("b");
    b.style.height = 3 + 47 * p + "px";
    return b;
  });
  c.querySelector(".wave").replaceChildren(...bars);
  a.onplay = () =>
    cards.forEach((other) => {
      if (other !== c) other.querySelector("audio").pause();
    });
  a.ontimeupdate = () =>
    bars.forEach((b, i) =>
      b.classList.toggle("on", i / bars.length < a.currentTime / a.duration),
    );
  c.querySelector(".heard").textContent =
    r.transcript || "No speech recognized";
  c.querySelector(".metrics").textContent =
    "WER " +
    pct(r.wer) +
    "  ·  CER " +
    pct(r.cer) +
    "  ·  " +
    r.asr_ms +
    " ms ASR";
  const k = r.continuity,
    notes = [];
  if (k.future.length) notes.push("Early reveal — " + k.future.join(", "));
  if (k.unknown.length) notes.push("Unverified fact — " + k.unknown.join(", "));
  if (k.shift === true)
    notes.push("Review address change to " + k.forms.join(", "));
  if (k.shift === false) notes.push("Usual address retained");
  c.querySelector(".checks").textContent =
    notes.join(" · ") || "No annotated conflict. Address check skipped.";
}
$("run").onclick = async () => {
  invalidate();
  const tag = version;
  $("run").disabled = true;
  $("status").textContent =
    "Running local speech models… First load takes longer.";
  try {
    const scene = {
      language: $("language").value,
      episode: Number($("episode").value),
      usual: $("usual").value,
      known: JSON.parse($("known").value),
      takes: cards.map((c, i) => ({
        line: c.querySelector("textarea").value,
        facts: $("facts" + i)
          .value.split(",")
          .map((x) => x.trim())
          .filter(Boolean),
      })),
    };
    const res = await fetch("/api/compare", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(scene),
    });
    const data = await res.json();
    if (tag !== version) return;
    if (!res.ok)
      throw Error(
        typeof data.detail === "string" ? data.detail : data.detail[0].msg,
      );
    data.results.forEach((r, i) => render(cards[i], r));
    review = {
      scene,
      results: data.results.map(({ audio, peaks, ...rest }) => rest),
    };
    $("status").textContent = "Ready. Listen before choosing a take.";
    $("editor").hidden = false;
  } catch (e) {
    if (tag === version) $("status").textContent = e.message;
  } finally {
    $("run").disabled = false;
  }
};
$("export").onclick = () => {
  if (!review) return;
  const record = {
    ...review,
    decision: $("pick").value,
    notes: $("notes").value,
  };
  const a = document.createElement("a");
  a.href = URL.createObjectURL(
    new Blob([JSON.stringify(record, null, 2)], { type: "application/json" }),
  );
  a.download = "scenecheck-review.json";
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 1000);
};
async function start() {
  cases = await (await fetch("/api/scenes")).json();
  for (const c of cases.filter((c) => c.scene.language === "hi"))
    $("scene").add(new Option(c.title, c.id.split("-")[0]));
  $("scene").onchange = $("language").onchange = select;
  document
    .querySelectorAll("#story input,#story select,textarea")
    .forEach((x) => (x.oninput = invalidate));
  select();
  $("run").disabled = false;
  const r = await (await fetch("/api/report")).json();
  for (const row of r.rows) {
    const tr = $("records").insertRow();
    [
      row.id + " / " + row.take,
      row.reference,
      row.transcript || "∅",
      row.prompted?.transcript ?? "—",
    ].forEach((t) => (tr.insertCell().textContent = t));
  }
  for (const [lang, s] of Object.entries(r.summary)) {
    const tr = $("summary").insertRow();
    const rows = r.rows.filter((row) => row.language === lang);
    const prompted =
      rows.reduce((n, x) => n + (x.prompted || x).word_edits, 0) /
      rows.reduce((n, x) => n + x.words, 0);
    [
      langNames[lang],
      pct(s.wer),
      lang === "en" ? "—" : pct(prompted),
      pct(s.cer),
      s.tts_rtf.toFixed(3),
    ].forEach((t) => (tr.insertCell().textContent = t));
  }
}
start().catch((e) => ($("status").textContent = e.message));
