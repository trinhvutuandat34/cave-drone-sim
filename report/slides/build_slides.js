// Build report/slides/team1_final_presentation.pptx
// Run: set NODE_PATH=D:\pptx_build\node_modules && node report/slides/build_slides.js
// Numbers come from report/FINAL_REPORT.md (same validation runs).
const fs = require("fs");
const path = require("path");
const pptxgen = require("pptxgenjs");
const { applyTheme } = require("C:/Users/user/AppData/Local/Claude-Data/claude_pzs8sxrjxfjjc/local-agent-mode-sessions/skills-plugin/81e0796c-88eb-4610-9ddf-35ea5554a306/d763a610-e13b-44b5-a660-861419d39dec/skills/pptx/scripts/apply_theme.js");

const ROOT = path.resolve(__dirname, "..", "..");
const FIG = (f) => path.join(ROOT, "report", "figures", f);
const OUT = path.join(ROOT, "report", "slides", "team1_final_presentation.pptx");

const THEME = {
  name: "Cave lamp",
  headFontFace: "Cambria",
  bodyFontFace: "Calibri",
  colors: {
    dk1: "1B242C", lt1: "FFFFFF", dk2: "2E3A45", lt2: "F1F4F6",
    accent1: "F2A33A", accent2: "2F7F86", accent3: "1F77B4", accent4: "E8710A", accent5: "8A8F94", accent6: "C0392B",
    hlink: "1F5FA8", folHlink: "6B4E8A",
  },
};
const HEX = { grey: "8A8F94", blue: "1F77B4", orange: "E8710A", purple: "7B3FA0", dorange: "B85C00", teal: "2F7F86", ink: "1B242C", mute: "2E3A45", grid: "D9DEE3" };

const pres = new pptxgen();
pres.layout = "LAYOUT_WIDE"; // 13.333 x 7.5
pres.theme = { headFontFace: THEME.headFontFace, bodyFontFace: THEME.bodyFontFace };
pres.title = "Team 1 cave rescue drone: final presentation";
pres.author = "Team 1";
const C = pres.SchemeColor;
const M = 0.6, CW = 13.333 - 2 * M;

// ---------- layouts
const FOOT = "Team 1  |  cave rescue drone  |  final presentation 2026-12-21";
function titlePlaceholder(color) {
  return { placeholder: { options: { name: "title", type: "title", x: M, y: 0.4, w: CW, h: 0.95, fontSize: 32, bold: true, color, valign: "middle", margin: 0 }, text: "" } };
}
pres.defineSlideMaster({
  title: "LIGHT", background: { color: C.background1 }, margin: [0.5, M, 0.7, M],
  objects: [titlePlaceholder(C.text1), { text: { text: FOOT, options: { x: M, y: 7.05, w: 8, h: 0.3, fontSize: 10, color: C.text2, margin: 0 } } }],
  slideNumber: { x: 12.1, y: 7.05, w: 0.63, h: 0.3, fontSize: 10, color: C.text2, align: "right" },
});
pres.defineSlideMaster({
  title: "DARK", background: { color: C.text1 }, margin: [0.5, M, 0.7, M],
  objects: [titlePlaceholder(C.background1), { text: { text: FOOT, options: { x: M, y: 7.05, w: 8, h: 0.3, fontSize: 10, color: C.background2, margin: 0 } } }],
  slideNumber: { x: 12.1, y: 7.05, w: 0.63, h: 0.3, fontSize: 10, color: C.background2, align: "right" },
});
pres.defineSlideMaster({ title: "COVER", background: { color: C.text1 }, margin: [0.5, M, 0.5, M], objects: [] });

// ---------- helpers
const pngSize = (f) => { const b = fs.readFileSync(f); return [b.readUInt32BE(16), b.readUInt32BE(20)]; };
function image(s, file, x, y, maxW, maxH, name, alt) {
  const [w0, h0] = pngSize(file); const k = Math.min(maxW / w0, maxH / h0);
  const w = w0 * k, h = h0 * k;
  s.addImage({ path: file, x: x + (maxW - w) / 2, y, w, h, altText: alt, objectName: name });
  return { w, h };
}
const shadow = () => ({ type: "outer", color: "000000", opacity: 0.12, blur: 6, offset: 2, angle: 90 });
function card(s, x, y, w, h, name, fill) {
  s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y, w, h, rectRadius: 0.1, fill: { color: fill || C.background2 }, line: { color: fill || C.background2, width: 0 }, objectName: name });
}
function text(s, t, x, y, w, h, o = {}) {
  s.addText(t, Object.assign({ x, y, w, h, margin: 0, isTextBox: true, fontSize: 16, color: C.text1, valign: "top" }, o));
}
function badge(s, n, x, y, name, d = 0.5) {
  s.addShape(pres.shapes.OVAL, { x, y, w: d, h: d, fill: { color: C.accent1 }, line: { color: C.accent1, width: 0 }, objectName: name });
  text(s, String(n), x, y, d, d, { align: "center", valign: "middle", bold: true, fontSize: 18, color: C.text1 });
}
function chip(s, big, label, x, y, w, h, name, dark) {
  card(s, x, y, w, h, name, dark ? C.text2 : undefined);
  text(s, big, x + 0.2, y + 0.12, w - 0.4, h * 0.55, { fontSize: 36, bold: true, color: dark ? C.accent1 : C.text1, valign: "middle", fontFace: THEME.headFontFace });
  text(s, label, x + 0.2, y + h * 0.58, w - 0.4, h * 0.38, { fontSize: 14, color: dark ? C.background1 : C.text2, valign: "top" });
}
function bullets(items, o = {}) {
  return items.map((t, i) => ({ text: t, options: Object.assign({ bullet: true, breakLine: i < items.length - 1, paraSpaceAfter: 6 }, o) }));
}
function titled(section, master, title) {
  const s = pres.addSlide({ masterName: master, sectionTitle: section });
  s.addText(title, { placeholder: "title" });
  return s;
}

// ---------- slides
let n = 0;
// 1 cover
pres.addSection({ title: "Opening" });
{
  const s = pres.addSlide({ masterName: "COVER", sectionTitle: "Opening" });
  image(s, path.join(ROOT, "report", "slides", "title_art.png"), 8.6, 0.55, 4.1, 6.4, "Route art", "Top view of ten flights from the base to the survivor");
  text(s, "TEAM 1  |  rescue_easy  |  2026-12-21", M, 1.3, 7.4, 0.4, { fontSize: 14, color: C.accent1, bold: true });
  text(s, "A cave rescue drone with SLAM", M, 1.9, 7.6, 1.9, { fontSize: 46, bold: true, color: C.background1, fontFace: THEME.headFontFace, valign: "top" });
  text(s, "From LiDAR sweep to a 318 s lap: how the agent maps, flies and lands, and what the data says about speed, altitude and slopes.", M, 4.0, 7.2, 1.3, { fontSize: 20, color: C.background2 });
  text(s, "Course asks: lap under 500 s, SLAM in the agent.", M, 5.7, 7.2, 0.4, { fontSize: 16, color: C.accent1 });
  s.addNotes("Opening. Course requirement: rescue lap under 500 s on the easy map, with SLAM in the agent. We submit agent 273e7238. The picture on the right is ten of its real flights: amber is the way in, teal the way back, white dot is the base, red star the survivor, about 280 m away.");
}
// 2 at a glance
{
  const s = titled("Opening", "LIGHT", "24 of 24 runs rescued the survivor and landed");
  const w = 2.85, g = (CW - 4 * w) / 3, y = 1.65, h = 2.1;
  chip(s, "24 / 24", "validation runs succeeded (10 standard, 10 with 20 m hint error, 4 unseen seeds)", M, y, w, h, "Stat runs");
  chip(s, "318 s", "median lap, standard hint. 319 s with a 20 m error", M + (w + g), y, w, h, "Stat lap");
  chip(s, "347 s", "slowest of its 24 runs. Limit is 500 s", M + 2 * (w + g), y, w, h, "Stat slowest");
  chip(s, "0.89 m/s", "worst rock hit. The frame breaks at 2.0 m/s", M + 3 * (w + g), y, w, h, "Stat hit");
  card(s, M, 4.1, CW, 2.5, "Agents panel");
  text(s, "Four agents compared on the same seeds", M + 0.3, 4.25, 6, 0.4, { fontSize: 18, bold: true });
  s.addTable([
    [{ text: "agent", options: { bold: true } }, { text: "SLAM", options: { bold: true } }, { text: "role", options: { bold: true } }, { text: "median lap std / e20", options: { bold: true } }],
    ["273e7238", "yes", "submitted: passes every safety gate", "318.2 / 318.8 s"],
    ["cfeb459b", "yes", "safe reference: passes every gate, slower", "328.8 / 340.9 s"],
    ["944818d4", "yes", "fast reference: fails two of our gates", "310.1 / 329.7 s"],
    ["7d87055", "no", "earlier baseline, comparison only", "320.6 / 348.8 s"],
  ], { x: M + 0.3, y: 4.7, w: CW - 0.6, colW: [1.7, 1.0, 5.3, 3.53], fontSize: 14, color: HEX.ink, border: { type: "solid", color: HEX.grid, pt: 0.75 }, rowH: 0.36, valign: "middle" });
  s.addNotes("Headline numbers for the submitted agent 273e7238: 24 of 24 validation runs succeeded, median 318.2 s with the exact hint and 318.8 s with a 20 m error, slowest 347 s against the 500 s limit, worst rock hit 0.89 m/s where a frame breaks at 2.0 m/s. We compare four agents on the same seeds, 92 runs in all: cfeb459b, the safe reference we submitted until December 12; 944818d4, the fast reference, which fails two of our gates; and 7d87055, the older agent without SLAM. Every one of the 92 runs succeeded. We did not reach our own target of a median under 300 s.");
}
// 3 task
{
  const s = titled("Opening", "LIGHT", "One 280 m flight into a cave, and back");
  const w = 3.9, g = (CW - 3 * w) / 2, y = 1.55, h = 1.15;
  chip(s, "280 m", "base to survivor, in a straight line, 20 m up", M, y, w, h, "Stat distance");
  chip(s, "18 m shaft", "vertical climb just below the survivor", M + w + g, y, w, h, "Stat shaft");
  chip(s, "0 or 20 m", "error on the survivor hint we are given", M + 2 * (w + g), y, w, h, "Stat hint");
  image(s, FIG("f3_route.png"), M, 2.9, CW, 3.15, "Route figure", "Top view of ten routes and a side view of one flight");
  text(s, "Success: reach within 3 m with a clear line of sight, then land within 3 m of the base. Noise on odometry, LiDAR dropouts, rotor dust, wall turbulence and ceiling pull are all simulated.", M, 6.15, CW, 0.75, { fontSize: 14, color: C.text2 });
  s.addNotes("The map is a DARPA SubT cave tile world. Base at the origin, survivor at x 150, y minus 237, z 20. The route is a long narrow tunnel system, then a vertical shaft of about 18 m. Left figure: ten standard-hint flights of the submitted agent, blue out, orange back. Right figure: height along one flight against the flyable space; the shaft climb sits between 330 and 350 m of flight. The agent only sees IMU, LiDAR, a down range finder, GPS outside, a survivor detector and the hint. We used the instructor's unmodified simulator.");
}
// 3b demo video (poster: make_poster.py)
{
  const s = titled("Opening", "LIGHT", "Seed 3 from take-off to landing, replayed at 3x");
  const vw = 8.5, vh = vw * 9 / 16, y = 1.5;
  s.addMedia({ type: "video", path: path.join(ROOT, "report", "demo", "team1_demo_seed3.mp4"), cover: "data:image/png;base64," + fs.readFileSync(path.join(ROOT, "report", "slides", "demo_poster.png")).toString("base64"), x: M, y, w: vw, h: vh, objectName: "Demo video" });
  const x = M + vw + 0.25, w = 13.333 - M - x, h = 1.1, g = (vh - 4 * h) / 3;
  chip(s, "294.6 s", "lap time, limit 500 s", x, y, w, h, "Stat demo lap");
  chip(s, "164.9 s", "survivor reached", x, y + (h + g), w, h, "Stat demo rescue");
  chip(s, "0.56 m/s", "one touchdown contact", x, y + 2 * (h + g), w, h, "Stat demo touchdown");
  chip(s, "0.18 m", "landed from base", x, y + 3 * (h + g), w, h, "Stat demo landing");
  text(s, "The submitted agent on the stock simulator, recorded in the viewer: the same flight as validation run seed 3. Click the video to play (1 min 44 s). File: report/demo/team1_demo_seed3.mp4.", M, y + vh + 0.12, CW, 0.5, { fontSize: 14, color: C.text2 });
  s.addNotes("Play the video. It is standard seed 3 of the submitted agent, flown by the instructor's unmodified simulator and recorded from the viewer at three times speed; the flight is identical to validation run seed 3 (same score and trails). Things to point out: the take-off and the tunnel entrance; the drone holding the middle of the passage; the climb up the 18 m shaft, where the props hide the roof from the LiDAR; the survivor found at 164.9 s; the return, 130 s against 165 s on the way out; and the landing 0.18 m from the base. The panel on the left shows the estimated position error. Lap 294.6 s, one low-speed touchdown contact at 0.56 m/s.");
}
// 4 architecture
pres.addSection({ title: "Method" });
{
  const s = titled("Method", "DARK", "From LiDAR sweep to velocity command");
  // native diagram: snake flow, row 1 left to right, row 2 right to left
  const bw = 2.2, bh = 1.35, cx = [M, M + 2.75, M + 5.5], ry = [1.6, 3.5];
  const box = (col, row, title, sub, name, hi) => {
    const x = cx[col], y = ry[row];
    s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y, w: bw, h: bh, rectRadius: 0.1, fill: { color: hi ? C.accent1 : C.text2 }, line: { color: hi ? C.accent1 : C.accent5, width: 1 }, objectName: name });
    text(s, title, x + 0.2, y + 0.12, bw - 0.4, 0.4, { fontSize: 18, bold: true, color: hi ? C.text1 : C.background1 });
    text(s, sub, x + 0.2, y + 0.55, bw - 0.4, 0.75, { fontSize: 14, color: hi ? C.text1 : C.background2 });
  };
  box(0, 0, "Sensors", "IMU, LiDAR, down range, GPS, detector", "Box sensors");
  box(1, 0, "SLAM", "keyframes, scan matching, loop closure, pose graph", "Box slam", true);
  box(2, 0, "Occupancy map", "0.5 m cells, rebuilt from corrected scans", "Box map");
  box(2, 1, "Planner", "frontier goals, clearance cost", "Box planner");
  box(1, 1, "Follower", "aim PID, speed caps, brakes", "Box follower");
  box(0, 1, "Autopilot", "velocity command to the drone", "Box autopilot");
  const arrow = (shape, x, y, w, h, name) => s.addShape(shape, { x, y, w, h, fill: { color: C.accent5 }, line: { color: C.accent5, width: 0 }, objectName: name });
  arrow(pres.shapes.RIGHT_ARROW, cx[0] + bw + 0.06, ry[0] + bh / 2 - 0.16, 0.43, 0.32, "Arrow 1");
  arrow(pres.shapes.RIGHT_ARROW, cx[1] + bw + 0.06, ry[0] + bh / 2 - 0.16, 0.43, 0.32, "Arrow 2");
  arrow(pres.shapes.DOWN_ARROW, cx[2] + bw / 2 - 0.16, ry[0] + bh + 0.06, 0.32, ry[1] - ry[0] - bh - 0.12, "Arrow 3");
  arrow(pres.shapes.LEFT_ARROW, cx[1] + bw + 0.06, ry[1] + bh / 2 - 0.16, 0.43, 0.32, "Arrow 4");
  arrow(pres.shapes.LEFT_ARROW, cx[0] + bw + 0.06, ry[1] + bh / 2 - 0.16, 0.43, 0.32, "Arrow 5");
  [[0, 0, 1], [1, 0, 2], [2, 0, 3], [2, 1, 3], [1, 1, 4], [0, 1, 4]].forEach((b, i) => badge(s, b[2], cx[b[0]] - 0.1, ry[b[1]] - 0.3, "Badge box " + (i + 1), 0.4));
  // mission modes strip feeds the planner
  const sy = 5.4, sh = 1.5, sw = cx[2] + bw - M;
  s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x: M, y: sy, w: sw, h: sh, rectRadius: 0.1, fill: { color: C.text2 }, line: { color: C.accent5, width: 1, dashType: "dash" }, objectName: "Modes strip" });
  text(s, "Mission modes choose the goal; breadcrumbs give a way home when the map has no route", M + 0.25, sy + 0.14, sw - 0.5, 0.6, { fontSize: 15, color: C.background1 });
  ["entrance", "explore", "search", "return", "land"].forEach((m, i) => {
    const cw = 1.34, cg = (sw - 0.5 - 5 * cw) / 4, x = M + 0.25 + i * (cw + cg);
    s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y: sy + 0.85, w: cw, h: 0.45, rectRadius: 0.1, fill: { color: C.text1 }, line: { color: C.accent1, width: 1 }, objectName: "Mode " + m });
    text(s, m, x, sy + 0.85, cw, 0.45, { fontSize: 14, bold: true, color: C.accent1, align: "center", valign: "middle" });
  });
  arrow(pres.shapes.UP_ARROW, cx[2] + bw / 2 - 0.16, ry[1] + bh + 0.06, 0.32, sy - ry[1] - bh - 0.12, "Arrow 6");
  const x = 8.7, w = 4.03;
  const rows = [["Sense", "LiDAR lite 16 x 256 at 10 Hz, IMU, range, GPS"], ["Localise", "pose-graph SLAM corrects odometry"], ["Map and plan", "occupancy grid, frontier goal, clearance path"], ["Fly", "speed is the smallest of six caps"]];
  rows.forEach((r, i) => {
    const y = 1.6 + i * 1.3;
    badge(s, i + 1, x, y + 0.05, "Badge " + (i + 1));
    text(s, r[0], x + 0.7, y, w - 0.7, 0.4, { fontSize: 20, bold: true, color: C.background1 });
    text(s, r[1], x + 0.7, y + 0.42, w - 0.7, 0.75, { fontSize: 16, color: C.background2 });
  });
  s.addNotes("Data flows left to right and top to bottom. Sensors feed the SLAM, which outputs one correction: a yaw and a translation. The occupancy map is rebuilt from corrected scans. Mission modes (entrance, explore, search, return, land) choose the goal; the planner finds a path; the follower turns it into a velocity command under several speed caps; the autopilot flies it. Breadcrumbs give a way home when the map has no route. The diagram page in the report HTML is interactive.");
}
// 5 mapping and planning
{
  const s = titled("Method", "LIGHT", "Mapping and planning in three ideas");
  const w = 3.9, g = (CW - 3 * w) / 2, y = 1.55, h = 3.6;
  const cols = [
    ["Occupancy grid", "0.5 m log-odds cells.", ["Rotor dust and airframe returns are dropped", "Straight up, where the LiDAR is blind, counts as weakly free: a shaft can be climbed"]],
    ["Frontier goals", "Explore toward unknown space.", ["Frontier scored by travel cost and distance to the hint", "Target the most open cell of a face, not its rim"]],
    ["Clearance path", "Fly where there is room.", ["Planner pays for rock within 1.5 m", "PID aims at a point 4 m ahead on the path"]],
  ];
  cols.forEach((c, i) => {
    const x = M + i * (w + g);
    card(s, x, y, w, h, "Card " + c[0]);
    badge(s, i + 1, x + 0.3, y + 0.3, "Badge " + (i + 1));
    text(s, c[0], x + 0.95, y + 0.3, w - 1.2, 0.5, { fontSize: 22, bold: true, valign: "middle" });
    text(s, c[1], x + 0.3, y + 1.0, w - 0.6, 0.4, { fontSize: 16, color: C.text2, italic: true });
    text(s, bullets(c[2]), x + 0.3, y + 1.5, w - 0.6, 2.0, { fontSize: 16 });
  });
  const cwid = 2.85, cgap = (CW - 4 * cwid) / 3;
  [["0.5 m", "occupancy cell size"], ["1.5 m", "rock distance the planner pays for"], ["4 m", "how far ahead on the path the PID aims"], ["3 m/s", "cruise speed cap"]].forEach((c, i) => chip(s, c[0], c[1], M + i * (cwid + cgap), 5.35, cwid, 1.45, "Stat param " + (i + 1)));
  s.addNotes("Three ideas carry the agent. One, a 0.5 m log-odds occupancy grid built from deskewed LiDAR returns; dust and returns that hit our own airframe are dropped. Two, frontier exploration: the goal is the edge between known free space and unknown, scored by travel cost and distance to the survivor hint. Three, a path that pays extra for rock within 1.5 m, followed by a PID aiming 4 m ahead. A detection alone is not trusted; the drone gets within 2 m before turning home, which leaves margin for the referee's 3 m rule.");
}
// 6 SLAM how
{
  const s = titled("Method", "LIGHT", "Why odometry drifts and how the pose graph fixes it");
  const w = 5.95, y = 1.55, h = 3.25;
  card(s, M, y, w, h, "Card drift");
  text(s, "The simulator's drift model", M + 0.3, y + 0.2, w - 0.6, 0.4, { fontSize: 20, bold: true });
  text(s, bullets(["Heading random walk, 0.0005 rad per square-root second", "Extra heading noise when turning", "Position noise per square-root metre", "8 times more along smooth tunnels no wall constrains"]), M + 0.3, y + 0.8, w - 0.6, 2.3, { fontSize: 16 });
  card(s, M + w + 0.23, y, w, h, "Card graph");
  text(s, "Our pose graph", M + w + 0.53, y + 0.2, w - 0.6, 0.4, { fontSize: 20, bold: true });
  text(s, bullets(["Keyframe every 2 m or 3 s", "Edges: odometry, scan match, loop closure", "Point-to-plane ICP; closures need a second one to confirm", "Gauss-Newton over all keyframes; map redrawn when one moves over 1 m"]), M + w + 0.53, y + 0.8, w - 0.6, 2.3, { fontSize: 16 });
  // pipeline
  const steps = ["LiDAR sweep", "Deskew", "Keyframe", "Scan match + loop closure", "Optimise graph", "Corrected pose, map"];
  const sw = 1.75, sg = (CW - steps.length * sw) / (steps.length - 1), sy = 5.2, sh = 1.2;
  steps.forEach((t, i) => {
    const x = M + i * (sw + sg);
    s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y: sy, w: sw, h: sh, rectRadius: 0.1, fill: { color: i === steps.length - 1 ? C.accent1 : C.text1 }, line: { color: C.text1, width: 0 }, objectName: "Step " + (i + 1) });
    text(s, t, x + 0.1, sy, sw - 0.2, sh, { fontSize: 15, bold: true, align: "center", valign: "middle", color: i === steps.length - 1 ? C.text1 : C.background1 });
    if (i < steps.length - 1) s.addShape(pres.shapes.RIGHT_ARROW, { x: x + sw + 0.02, y: sy + sh / 2 - 0.13, w: sg - 0.04, h: 0.26, fill: { color: C.accent5 }, line: { color: C.accent5, width: 0 }, objectName: "Arrow " + (i + 1) });
  });
  s.addNotes("The simulator drifts the odometry in four ways: a heading random walk, extra heading noise when turning, position noise per metre, and eight times more position noise along directions no wall faces, such as a smooth straight tunnel. A small heading error swings every later metre sideways, so heading dominates. Our SLAM is a pose graph. Scans are deskewed with the drone's velocity so motion smear stays out of the map, grouped into keyframes, matched to recent keyframes with point-to-plane ICP, and checked against older ones for loop closures. A single loop closure waits for a second one to confirm, because caves repeat themselves. Gauss-Newton optimises all keyframes; if any moved more than a metre the grid is rebuilt from stored scans.");
}
// 7 SLAM result
{
  const s = titled("Method", "LIGHT", "SLAM halves the map error at rescue and fixes the landing");
  image(s, FIG("f4_drift_time.png"), M, 1.5, CW, 3.55, "Drift figure", "Median position error over time, raw odometry and corrected frame, four agents");
  const w = 3.9, g = (CW - 3 * w) / 2, y = 5.2, h = 1.65;
  chip(s, "2.3 to 1.2 m", "median corrected error at rescue, without SLAM and submitted agent", M, y, w, h, "Stat outbound");
  chip(s, "9.5 to 4.9 m", "worst corrected error at rescue (3.1 m for cfeb459b)", M + w + g, y, w, h, "Stat rescue");
  chip(s, "1.0 to 0.09 m", "worst corrected error at landing", M + 2 * (w + g), y, w, h, "Stat landing");
  s.addNotes("Grey is raw odometry, the coloured line is the frame the agent works in. Without SLAM, left, the corrected frame equals odometry until the return. With SLAM the outbound error stays between 1 and 1.5 m at rescue, because position along a featureless tunnel still drifts until a loop closes. On the way home loop closures and the anchor near the base pull the error to a few centimetres, under 0.1 m in every SLAM run we have logs for. The worst case without SLAM was standard seed 2 with 9.5 m: the exact hint fell inside rock, and the agent only found the survivor through a 30 s fallback rule; lap 391.7 s. With SLAM that seed took 311 to 318 s. Be honest about one thing: the submitted agent's worst case at rescue, 4.9 m on standard seed 13, is larger than the references' 3.1 and 3.3 m; the correction was worse than raw odometry at that moment, the run still succeeded, and we have not traced why. Six of the 24 cfeb459b runs have no archived progress log, so its numbers use 18 runs.");
}
// 8 results
pres.addSection({ title: "Results" });
{
  const s = titled("Results", "LIGHT", "Median lap is 318 s against a 500 s limit");
  s.addChart(pres.charts.BAR, [
    { name: "7d87055 (no SLAM)", labels: ["Standard hint", "20 m hint error"], values: [320.6, 348.8] },
    { name: "cfeb459b (safe ref.)", labels: ["Standard hint", "20 m hint error"], values: [328.8, 340.9] },
    { name: "944818d4 (fast ref.)", labels: ["Standard hint", "20 m hint error"], values: [310.1, 329.7] },
    { name: "273e7238 (submitted)", labels: ["Standard hint", "20 m hint error"], values: [318.2, 318.8] },
  ], {
    x: M, y: 1.5, w: 7.6, h: 5.3, barDir: "col", barGrouping: "clustered", chartColors: [HEX.grey, HEX.blue, HEX.orange, HEX.purple],
    showTitle: true, title: "Median lap time over seeds 0-9 (s). Axis top = 500 s limit", titleFontSize: 14, titleColor: HEX.ink, titleFontFace: "+mn-lt",
    showValue: true, dataLabelPosition: "outEnd", dataLabelFontSize: 12, dataLabelColor: HEX.ink, dataLabelFormatCode: "0.0", dataLabelFontFace: "+mn-lt",
    valAxisMinVal: 0, valAxisMaxVal: 500, valAxisMajorUnit: 100, valAxisLabelFontSize: 12, valAxisLabelColor: HEX.mute, valAxisLabelFontFace: "+mn-lt",
    catAxisLabelFontSize: 14, catAxisLabelColor: HEX.ink, catAxisLabelFontFace: "+mn-lt", valGridLine: { color: HEX.grid, size: 0.75 }, catGridLine: { style: "none" },
    showLegend: true, legendPos: "b", legendFontSize: 12, legendColor: HEX.ink, legendFontFace: "+mn-lt",
  });
  card(s, 8.5, 1.5, 4.23, 5.3, "Reading panel");
  text(s, "Reading the chart", 8.8, 1.7, 3.7, 0.4, { fontSize: 20, bold: true });
  text(s, bullets([
    "273e7238 is 25.2 s faster than the no-SLAM baseline (Wilcoxon p 0.0005)",
    "18.6 s faster than cfeb459b over 24 runs (p < 0.0001)",
    "Same speed as 944818d4: median difference +0.9 s (p 0.24)",
    "The references' gains over the baseline were not significant (p 0.31, 0.14)",
  ]), 8.8, 2.3, 3.65, 4.3, { fontSize: 16 });
  s.addNotes("Medians over seeds 0 to 9, standard hint and 20 m hint error. All four are far under the 500 s limit. Unlike the two references, the submitted agent is measurably faster than the no-SLAM baseline: minus 25.2 s on average over 20 paired seeds, faster on 15 of them, one-sided Wilcoxon p 0.0005. Over all 24 paired runs it is 18.6 s faster than cfeb459b, faster on 21 of 24. Against the fast reference 944818d4 it is the same speed: the mean difference is minus 9.5 s only because 944818d4 has slow tails of 418 and 396 s; the median difference is plus 0.9 s, p 0.24. The two references were not significantly faster than the baseline. Per-seed laps are in the backup slides.");
}
// 9 safety
{
  const s = titled("Results", "LIGHT", "The submitted agent: the fast lap without the contacts");
  const w = 2.6, y = 1.5, h = 5.3;
  const col = (x, name, color, rows, nm) => {
    card(s, x, y, w, h, "Card " + name);
    text(s, name, x + 0.2, y + 0.2, w - 0.4, 0.45, { fontSize: 22, bold: true, color });
    rows.forEach((r, i) => {
      text(s, r[0], x + 0.2, y + 0.95 + i * 1.07, w - 0.4, 0.35, { fontSize: 13, color: C.text2 });
      text(s, r[1], x + 0.2, y + 1.3 + i * 1.07, w - 0.4, 0.55, { fontSize: 19, bold: true });
    });
  };
  col(M, "273e7238", HEX.purple, [["median lap, 20 runs", "318.2 s"], ["in-flight contacts", "2 in 2 runs"], ["worst single hit", "0.89 m/s"], ["our six safety gates", "all pass"]]);
  col(M + w + 0.2, "cfeb459b", C.accent3, [["median lap, 20 runs", "331.8 s"], ["in-flight contacts", "4 in 4 runs"], ["worst single hit", "0.90 m/s"], ["our six safety gates", "all pass"]]);
  col(M + 2 * (w + 0.2), "944818d4", C.accent4, [["median lap, 20 runs", "316.3 s"], ["in-flight contacts", "13 in 8 runs"], ["worst single hit", "1.38 m/s"], ["our six safety gates", "S1, S2 fail"]]);
  s.addChart(pres.charts.BAR, [
    { name: "Outbound to rescue", labels: ["7d87055", "cfeb459b", "944818d4", "273e7238"], values: [206, 204, 196, 186] },
    { name: "Return and landing", labels: ["7d87055", "cfeb459b", "944818d4", "273e7238"], values: [138, 134, 133, 133] },
  ], {
    x: 8.95, y: 1.5, w: 3.78, h: 5.3, barDir: "bar", barGrouping: "stacked", chartColors: [HEX.blue, HEX.dorange],
    showTitle: true, title: "Where the time goes (mean s, 20 runs)", titleFontSize: 14, titleColor: HEX.ink, titleFontFace: "+mn-lt",
    showValue: true, dataLabelPosition: "ctr", dataLabelFontSize: 14, dataLabelColor: "FFFFFF", dataLabelFormatCode: "0", dataLabelFontFace: "+mn-lt",
    valAxisMinVal: 0, valAxisMaxVal: 400, valAxisMajorUnit: 100, valAxisLabelFontSize: 12, valAxisLabelColor: HEX.mute, valAxisLabelFontFace: "+mn-lt",
    catAxisLabelFontSize: 14, catAxisLabelColor: HEX.ink, catAxisLabelFontFace: "+mn-lt", catAxisOrientation: "maxMin", valGridLine: { color: HEX.grid, size: 0.75 }, catGridLine: { style: "none" },
    showLegend: true, legendPos: "b", legendFontSize: 12, legendColor: HEX.ink, legendFontFace: "+mn-lt",
  });
  s.addNotes("We fixed the acceptance gates before the SLAM tests: every seed succeeds, no hit of 1.34 m/s or more, at most 9 in-flight contacts in 8 runs, touchdown contacts not significantly above the baseline, landing within 3 m, battery at least 0.55. The submitted agent 273e7238 and cfeb459b pass all of them. 944818d4 is one constant away from cfeb459b (FLOWN_UP) and about 15 s faster in median, but one hit reached 1.38 m/s in a low pocket next to the shaft floor, and it had 13 in-flight contacts in 8 runs; we kept it as the fast reference by exception. 273e7238 has 944818d4's lap time with 2 in-flight contacts and a worst hit of 0.89 m/s. Right chart: the return is the same for every agent, about 133 to 138 s, 360 m at 2.7 m/s against the 3 m/s cap. The whole gain is on the outbound leg: 186 s against 204 s for cfeb459b. The next slide shows where.");
}
// 9b what changed: five screened changes and the shaft
{
  const s = titled("Results", "LIGHT", "Where the 18 s come from: five changes and the shaft");
  const ch = [
    ["FLOWN_UP", "Cells straight above a flown cell, up to the next rock, count as course: climb the shaft you are in"],
    ["LAT", "From 2.5 m over a flown column, free cells up to 5 m aside count too: cross to the ledge"],
    ["MAP_BRAKE", "In a steep climb, brake for rock the map holds 2 m ahead, where the LiDAR is blind"],
    ["ROOF_CONFIRM", "A roof drops a goal only if the map holds rock within 1 m over the gap"],
    ["SEARCH_NEAR", "With a hint error, 30 s near the hint also starts the search"],
  ];
  const w = 2.3, g = (CW - 5 * w) / 4, y = 1.5, h = 2.75;
  ch.forEach((c, i) => {
    const x = M + i * (w + g);
    card(s, x, y, w, h, "Change " + c[0]);
    text(s, c[0], x + 0.2, y + 0.18, w - 0.4, 0.4, { fontSize: 16, bold: true, color: HEX.purple });
    text(s, c[1], x + 0.2, y + 0.65, w - 0.4, 2.0, { fontSize: 14 });
  });
  const cw = 3.9, cg = (CW - 3 * cw) / 2, cy = 4.45, chh = 1.6;
  chip(s, "132 s", "the three SLAM agents reach the foot of the shaft together (mean of 20 runs)", M, cy, cw, chh, "Stat shaft enter");
  chip(s, "21 vs 27.5 s", "to climb the shaft, 273e7238 against cfeb459b", M + cw + cg, cy, cw, chh, "Stat climb");
  chip(s, "33 vs 44 s", "from the top of the shaft to the survivor", M + 2 * (cw + cg), cy, cw, chh, "Stat top");
  text(s, "Each change was screened alone on paired seeds against its parent; the result was validated on 24 runs. LAT's parent 264ebef8 hit rock at 1.37 m/s on one seed; with LAT that seed's worst hit was 0.47 m/s.", M, 6.2, CW, 0.7, { fontSize: 14, color: C.text2 });
  s.addNotes("The submitted agent is cfeb459b plus five changes, each screened alone on paired seeds before it was kept. FLOWN_UP: cells straight above a cell the drone has flown, up to the next rock, count as part of the course in rescue planning; the referee's course test casts rays up and down, and these cells pass it. LAT: from 2.5 m above the top of such a column, known free cells up to 5 m to the side count too, so a climb can cross over to a ledge without dropping back under an overhang it has seen. MAP_BRAKE brakes in a steep climb for rock the map already holds, where the props hide it from the LiDAR. ROOF_CONFIRM stops steep shaft walls reading as a roof. SEARCH_NEAR starts the search near an inexact hint after 30 s. The numbers: the three SLAM agents reach the foot of the shaft at about 132 s. The submitted agent climbs it in 21 s against 27.5 s for cfeb459b and needs 33 s from the top to the survivor against 44 s. That is the 18 s. One caveat we disclose: our audit of the LAT screen first used a test that could not fail, then flagged rock behind a tunnel ceiling; we corrected it after the first result, wrote that down, and let the 24-run validation decide.");
}
// 10 Q1 speed vs error
pres.addSection({ title: "The four questions" });
{
  const s = titled("The four questions", "LIGHT", "Speed against mapping error: speed was not the cost");
  image(s, FIG("f5_speed_error.png"), M, 1.5, 8.2, 2.75, "Speed figure", "Odometry error per metre and corrected error by speed bin");
  card(s, 9.1, 1.5, 3.63, 2.75, "Card finding");
  text(s, "Raw error per metre rises with speed for the references, not for 273e7238 (r 0.13 or less). Error after correction is lowest in the fast windows.", 9.3, 1.65, 3.25, 2.5, { fontSize: 15 });
  const w = 3.9, g = (CW - 3 * w) / 2, y = 4.5, h = 2.3;
  const cards = [
    ["The agent", "Flies at the 3 m/s cap and slows only for rock: clearance cap, tube and closing brakes, 1.5 m/s blind climb, map brake. No cap reads mapping error."],
    ["Why speed is cheap here", "Odometry noise accrues per metre, not per second. LiDAR smear (0.3 m per sweep at 3 m/s) is removed by deskewing."],
    ["Why slow is costly", "At 2 m/s the 360 m return takes 180 s, not 133 s. The price of speed is control safety, not map error."],
  ];
  cards.forEach((c, i) => {
    const x = M + i * (w + g);
    card(s, x, y, w, h, "Card " + c[0]);
    text(s, c[0], x + 0.25, y + 0.18, w - 0.5, 0.4, { fontSize: 18, bold: true });
    text(s, c[1], x + 0.25, y + 0.68, w - 0.5, 1.55, { fontSize: 14 });
  });
  s.addNotes("Professor's question: fast flight may give a bigger mapping error, slow flight is accurate but too slow, so go fast where there are few obstacles. In this simulator the odometry position noise accumulates per metre flown, not per second; only the heading random walk grows with time, so slower flight adds drift. What grows with speed is LiDAR smear, about 0.3 m per sweep at 3 m/s, and the SLAM front end removes it by deskewing. Data from 10 s windows: for the two references raw odometry error added per metre is higher in fast windows; for the submitted agent it is not, 2.2 mm per metre at 2.9 m/s and above. The correlation is weak either way, and the likely reason is route: the drone is fastest in long smooth tunnels, which are degenerate for scan matching. We did not separate the two. The error left after correction is lowest in the fast windows, mostly on the return after loop closures. Across whole runs mean speed and final error are unrelated. So the agent flies at the cap and slows only for rock, which matches go fast where there are few obstacles. Association, not a controlled test.");
}
// 11 Q2 altitude
{
  const s = titled("The four questions", "LIGHT", "Altitude: the drone flies mid-passage, 3.6 m up");
  image(s, FIG("f6_height.png"), M, 1.5, 8.2, 2.65, "Height figure", "Histograms of height above floor and room below ceiling");
  const cx = 9.1, cw = 3.63;
  chip(s, "3.6 m", "median height above the floor (10th to 90th percentile 1.4 to 6.0 m)", cx, 1.5, cw, 1.3, "Stat floor");
  chip(s, "3.9 m", "median room below the ceiling on the way out", cx, 2.95, cw, 1.2, "Stat ceiling");
  const w = 3.9, g = (CW - 3 * w) / 2, y = 4.45, h = 2.35;
  const cards = [
    ["Near the ceiling", "Suction pulls up to 0.35 g within 0.8 m. The LiDAR cannot see above 33 degrees, so a roof shows up late."],
    ["Near the floor", "Rotor dust makes false returns below 1 m. Ground effect lifts the drone within 0.6 m."],
    ["The shaft", "The one place to be high: the survivor is at z 20. Climb about 18 m at 1.5 m/s in the blind cone."],
  ];
  cards.forEach((c, i) => {
    const x = M + i * (w + g);
    card(s, x, y, w, h, "Card " + c[0]);
    text(s, c[0], x + 0.25, y + 0.18, w - 0.5, 0.4, { fontSize: 18, bold: true });
    text(s, c[1], x + 0.25, y + 0.68, w - 0.5, 1.6, { fontSize: 14 });
  });
  s.addNotes("Professor's question: from the entrance on, fly high or low, since the terrain is known. The agent has no altitude policy: the planner picks free cells with 1.5 m of clearance and targets the most open cell of a frontier, so the drone ends up between floor and ceiling. A term that held the drone on its current level was removed because it kept the drone on a chamber floor while the way up was already open. Measured on the 24 runs of the submitted agent against the true flyable map, offline: median height above the floor 3.6 m out and 3.7 m back, room below the ceiling 3.9 and 3.8 m. The earlier agents flew the same way. Both ends cost something in this simulator, as the cards say. What we did not do: compare a fixed high or low policy, so we cannot claim the middle beats either end.");
}
// 12 Q3 slope
{
  const s = titled("The four questions", "LIGHT", "Slopes: down on the way back, level on the way out");
  image(s, FIG("f7_slope.png"), M, 1.5, 5.2, 4.3, "Slope figure", "Drone drop against floor drop in 5 second windows");
  const x = 6.3, w = 6.43;
  chip(s, "38 %", "of the floor drop followed on the way out (129 windows)", x, 1.5, 3.1, 1.75, "Stat out");
  chip(s, "54 %", "followed on the way back (227 windows)", x + 3.33, 1.5, 3.1, 1.75, "Stat back");
  card(s, x, 3.5, w, 2.3, "Card slope");
  text(s, bullets([
    "Row of dots at 7.5 m: the shaft descent, 1.5 m/s for 5 s",
    "Outbound: the frontier goal decides, so the drone crosses ledges and pits at its own level",
    "Return: the path goes down with the terrain as fast as the vertical limit allows",
  ]), x + 0.3, 3.7, w - 0.6, 2.0, { fontSize: 15 });
  text(s, "Windows: floor under the drone drops 1.5 m or more in 5 s while it moves 3 m or more sideways. This describes behaviour; we have no forced terrain-following run to compare.", M, 6.05, CW, 0.8, { fontSize: 14, color: C.text2 });
  s.addNotes("Professor's question: going down a slope, follow the terrain or hold altitude. The planner has no term for either; a path goes where the cost is lowest. We took every 5 s window where the floor under the drone drops by 1.5 m or more while the drone moves at least 3 m sideways and compared how far the drone dropped. On the way out the submitted agent follows 38 percent of the floor drop, median over 129 windows: it explores, so the frontier goal pulls it, and it crosses ledges at its own level. On the way back 54 percent over 227 windows; cfeb459b showed the same split, 27 and 67 percent. The cluster at 7.5 m is the shaft: 1.5 m/s vertical limit times 5 s. So on the return the drone comes down with the terrain as fast as the limit allows. This is a description, not an ablation.");
}
// 13 Q4 hint
{
  const s = titled("The four questions", "LIGHT", "The survivor hint: a 20 m error costs 0.6 s");
  const steps = [
    ["Hint is inside rock", "With a 20 m error the hint is 6 to 20 m from any flyable space on seeds 0 to 9."],
    ["Search starts", "Within the stated error, or after 30 s within the error plus detector range, or within 5 m plus 2% of distance flown (drift)."],
    ["Sweep nearest floor first", "The survivor is as likely at the edge of the error ball as at its middle. Floor past the ball costs 2 points per metre."],
    ["Confirm, then go home", "Detector range 6 m. Approach within 2 m before turning, leaving margin for the 3 m rule."],
  ];
  const w = 2.8, g = (CW - 4 * w) / 3, y = 1.55, h = 3.1;
  steps.forEach((t, i) => {
    const x = M + i * (w + g);
    card(s, x, y, w, h, "Step card " + (i + 1));
    badge(s, i + 1, x + 0.25, y + 0.25, "Badge " + (i + 1));
    text(s, t[0], x + 0.25, y + 0.9, w - 0.5, 0.65, { fontSize: 17, bold: true });
    text(s, t[1], x + 0.25, y + 1.55, w - 0.5, 1.5, { fontSize: 13 });
    if (i < 3) s.addShape(pres.shapes.RIGHT_ARROW, { x: x + w + 0.03, y: y + h / 2 - 0.12, w: g - 0.06, h: 0.24, fill: { color: C.accent5 }, line: { color: C.accent5, width: 0 }, objectName: "Arrow " + (i + 1) });
  });
  const cw = 3.9, cg = (CW - 3 * cw) / 2, cy = 4.95, ch = 1.85;
  chip(s, "+0.6 s", "median lap with a 20 m error, submitted agent (318.2 to 318.8 s; mean +11 s)", M, cy, cw, ch, "Stat slam");
  chip(s, "+12 s", "same gap for cfeb459b (329 to 341 s)", M + cw + cg, cy, cw, ch, "Stat cfeb");
  chip(s, "+28 s", "for the no-SLAM baseline (321 to 349 s). All error-20 runs succeeded", M + 2 * (cw + cg), cy, cw, ch, "Stat base");
  s.addNotes("The survivor hint is either exact or 20 m off, in a random direction. With the error, the hint lies inside rock, so the agent has to search. The search starts within the stated error of the hint. A second trigger covers odometry drift: after 30 s within 5 m plus 2 percent of the distance flown, as if the hint carried that much error. A third, SEARCH_NEAR, starts it after 30 s within the stated error plus the detector range. While searching, the drone sweeps the nearest unsurveyed floor first. Detections only count after approaching within 2 m. Effect: for the submitted agent the median lap is only 0.6 s longer with a 20 m error and the mean 11 s longer; for cfeb459b the median was 12 s longer; without SLAM the gap was 28 s. All ten error-20 runs of every agent succeeded.");
}
// 14 lessons
pres.addSection({ title: "Wrap-up" });
{
  const s = titled("Wrap-up", "LIGHT", "67 versions tried, 4 accepted");
  const t = [
    ["Nov", "PID on a recorded route 528 s; first explorers 650 to 920 s"],
    ["Dec 1-2", "Speed pass: 4 m aim, 3 m/s cap, dust filter, shaft column. Median 320.6 s, 20 of 20"],
    ["Dec 4", "Eight controller changes. None safe: five hit rock at 1.24 to 1.44 m/s"],
    ["Dec 4-10", "SLAM required. Roof rules, landing bench (8 rules failed), gates S1 to S6"],
    ["Dec 10-12", "cfeb459b accepted, 944818d4 by exception. 273e7238 passes every gate at 944818d4's speed: submitted"],
  ];
  const w = 2.3, g = (CW - 5 * w) / 4, y = 1.55, h = 2.6;
  t.forEach((r, i) => {
    const x = M + i * (w + g);
    card(s, x, y, w, h, "Timeline " + r[0]);
    text(s, r[0], x + 0.2, y + 0.18, w - 0.4, 0.4, { fontSize: 18, bold: true, color: C.accent2 });
    text(s, r[1], x + 0.2, y + 0.7, w - 0.4, 1.8, { fontSize: 14 });
  });
  const lw = 3.9, lg = (CW - 3 * lw) / 2, ly = 4.5, lh = 2.2;
  const L = [
    ["Two seeds prove nothing", "Every route change flew a different outbound. We screened on six paired seeds, validated on twenty plus unseen."],
    ["Failures were not in mapping", "Roof, shaft and landing. Most hits over 1.2 m/s came climbing into the LiDAR's blind cone."],
    ["Gates first", "We fixed the gates before testing, so a faster average could not buy back safety."],
  ];
  L.forEach((r, i) => {
    const x = M + i * (lw + lg);
    card(s, x, ly, lw, lh, "Lesson " + (i + 1), C.text1);
    text(s, r[0], x + 0.25, ly + 0.15, lw - 0.5, 0.4, { fontSize: 17, bold: true, color: C.accent1 });
    text(s, r[1], x + 0.25, ly + 0.62, lw - 0.5, 1.4, { fontSize: 14, color: C.background1 });
  });
  s.addNotes("The ledger lists every version of team1.py, rejected ones included: 67 entries, 44 of them with a stored code copy, 4 accepted; the last, bf7a1d79, is 273e7238 with its helper file renamed for submission and flies the same. Early on a PID agent flew a recorded route in 528 s and the first map-based explorers took 650 to 920 s. The December 1 to 2 speed pass reached a 320.6 s median with 20 of 20 successes, no SLAM. The lap-time push that followed tried eight controller and planner changes; five produced hits of 1.24 to 1.44 m/s because a faster route led into a tall chamber where the roof cannot be seen and ceiling suction pinned the drone. SLAM was then required, so we rebuilt on top of it: roof rules, a landing bench on which eight rules failed, and the acceptance gates. cfeb459b passed them; 944818d4 was faster but failed two; the last round of changes on top of them, ending in 273e7238, kept the speed and passed every gate. Lessons: a change that helps on two seeds usually does nothing on twenty; the failures were roof, shaft and landing, not mapping; fixed gates kept us honest.");
}
// 15 limits
{
  const s = titled("Wrap-up", "LIGHT", "What we did not achieve");
  const w = 5.95, y = 1.55, h = 5.2;
  card(s, M, y, w, h, "Card limits");
  text(s, "Limits", M + 0.3, y + 0.2, w - 0.6, 0.45, { fontSize: 22, bold: true });
  text(s, bullets([
    "Our target, median under 300 s, is not met: 318 s and 319 s",
    "Not faster than 944818d4, only safer",
    "Touchdown contacts in most runs (15 in 15 of 20), set mostly by the simulator's floor gusts",
    "Worst error at rescue 4.9 m on one seed, cause not traced",
    "LAT screen passed under an audit rule corrected after its first result",
    "One map, two hint settings, seeds 0 to 13",
  ]), M + 0.3, y + 0.85, w - 0.6, 4.2, { fontSize: 18 });
  card(s, M + w + 0.23, y, w, h, "Card next", C.text1);
  text(s, "What we would do next", M + w + 0.53, y + 0.2, w - 0.6, 0.45, { fontSize: 22, bold: true, color: C.accent1 });
  text(s, bullets([
    "Trace the 4.9 m rescue error on standard seed 13",
    "Shorten the outbound leg: 186 s against a 133 s return",
    "Run a forced fixed-altitude and terrain-following test, so questions 2 and 3 become ablations",
    "Try other maps and noise presets",
  ], { color: C.background1 }), M + w + 0.53, y + 0.85, w - 0.6, 4.2, { fontSize: 18, color: C.background1 });
  s.addNotes("Be direct about limits. We did not reach our own target of a median under 300 s. The submitted agent is significantly faster than the no-SLAM baseline and than cfeb459b, but only as fast as 944818d4; what it adds over 944818d4 is safety. Its worst corrected error at rescue, 4.9 m on standard seed 13, is larger than the references', and we have not traced it. The LAT screen passed under an audit rule we corrected after its first result; we disclosed that and let the 24-run validation on the unchanged gates decide. Touchdown contacts happen in most runs; they are low speed and the simulator's floor gusts set their rate, but they are a real weakness. The fast reference misses two of our own gates. Everything was flown on one map. The altitude and slope sections describe behaviour; they are not ablations. Next steps follow from the failures we saw.");
}
// 16 close
{
  const s = pres.addSlide({ masterName: "DARK", sectionTitle: "Wrap-up" });
  s.addText("Try it and ask us", { placeholder: "title" });
  card(s, M, 1.6, 7.4, 3.2, "Run card", C.text2);
  text(s, "Fly seed 3 in the viewer", M + 0.3, 1.8, 6.8, 0.4, { fontSize: 18, bold: true, color: C.accent1 });
  text(s, "python -m cavesim.run --agent agents.team1\n  --map rescue_easy --drones 1 --lidar lite\n  --seed 3 --wait", M + 0.3, 2.4, 6.8, 1.2, { fontSize: 15, color: C.background1, fontFace: "Courier New" });
  text(s, "Evaluate: python -m agents.eval_rescue --agent agents.team1 --seeds 0 1 2 3 4 5 6 7 8 9", M + 0.3, 3.75, 6.8, 0.9, { fontSize: 14, color: C.background2 });
  text(s, "Report, replay page and data", 8.4, 1.6, 4.3, 0.4, { fontSize: 18, bold: true, color: C.accent1 });
  text(s, bullets(["report/final_report.html: replay any of 92 runs", "report/FINAL_REPORT.docx and .md", "team1_wip/history: every run and version"], { color: C.background1 }), 8.4, 2.15, 4.3, 2.6, { fontSize: 15, color: C.background1 });
  text(s, "Questions?", M, 5.4, CW, 1.0, { fontSize: 44, bold: true, color: C.background1, fontFace: THEME.headFontFace });
  s.addNotes("Close. The replay page in the report lets anyone fly any validation run and read error and height live. Everything runs on the instructor's unmodified simulator. Backup slides follow: per-seed laps, speed caps, glossary.");
}
// 17 backup per seed
pres.addSection({ title: "Backup" });
{
  const s = titled("Backup", "LIGHT", "Backup: lap time per seed (s)");
  const std = { a: [315.9, 320.8, 391.7, 311.1, 312.0, 321.9, 346.5, 320.5, 325.6, 320.4], b: [329.9, 304.7, 311.3, 353.1, 331.7, 327.7, 327.3, 324.6, 338.2, 349.7], c: [329.8, 299.2, 308.5, 356.7, 302.6, 331.1, 303.9, 306.0, 311.7, 323.8], d: [319.5, 299.9, 318.2, 294.6, 324.3, 318.4, 318.2, 324.3, 308.4, 306.7] };
  const e20 = { a: [349.4, 329.6, 325.3, 398.0, 393.4, 345.2, 348.2, 385.1, 332.9, 388.2], b: [320.9, 362.6, 314.8, 337.6, 344.1, 381.9, 380.0, 322.2, 331.9, 351.3], c: [364.4, 340.4, 340.9, 304.7, 313.6, 395.6, 303.4, 319.0, 418.1, 306.8], d: [316.0, 345.1, 313.8, 305.9, 321.5, 347.2, 331.5, 342.5, 307.4, 313.6] };
  const H = (t) => ({ text: t, options: { bold: true, fill: { color: "DCE6F2" }, align: "center" } });
  const rows = [[H("seed"), H("7d87055"), H("cfeb459b"), H("944818d4"), H("273e7238"), H("7d87055 e20"), H("cfeb459b e20"), H("944818d4 e20"), H("273e7238 e20")]];
  for (let i = 0; i < 10; i++) rows.push([String(i), std.a[i], std.b[i], std.c[i], std.d[i], e20.a[i], e20.b[i], e20.c[i], e20.d[i]].map((v, k) => ({ text: typeof v === "number" ? v.toFixed(1) : v, options: { align: "center", fill: { color: i % 2 ? "F1F4F6" : "FFFFFF" } } })));
  rows.push(["median", "320.6", "328.8", "310.1", "318.2", "348.8", "340.9", "329.7", "318.8"].map((v) => ({ text: v, options: { align: "center", bold: true, fill: { color: "FBE3BC" } } })));
  s.addTable(rows, { x: M, y: 1.45, w: CW, colW: [1.01, 1.39, 1.39, 1.39, 1.39, 1.39, 1.39, 1.39, 1.39], fontSize: 13, color: HEX.ink, border: { type: "solid", color: HEX.grid, pt: 0.75 }, rowH: 0.42, valign: "middle" });
  s.addNotes("Per-seed lap times for the four agents, standard hint on the left, 20 m hint error on the right. Unseen standard seeds 10 to 13 were flown only for validation: 273e7238 315.0, 308.6, 319.1 and 329.6 s, median 317.1 s; cfeb459b median 331.0 s; 944818d4 median 318.8 s.");
}
// 18 backup caps
{
  const s = titled("Backup", "LIGHT", "Backup: the six speed caps");
  const H = (t) => ({ text: t, options: { bold: true, fill: { color: "DCE6F2" } } });
  const rows = [
    [H("cap"), H("value"), H("why")],
    ["cruise", "3 m/s", "airframe limit"],
    ["side clearance", "1.2 m/s at 0.5 m from rock, rising 3 m/s per metre to full speed at 1.1 m; never below 0.6", "wall turbulence is strong within 1.2 m"],
    ["tube brake", "sqrt(2a(d - 0.6)) - 0.3 along the velocity, a = 3 m/s^2", "stop before rock straight ahead"],
    ["closing brake", "sqrt(2a(d - 0.5)), not below 0.4 m/s, on the speed toward the nearest return", "rock met at a slant"],
    ["blind climb", "1.5 m/s when climbing steeper than 25 degrees above the horizon", "props hide everything above 33 degrees from the LiDAR"],
    ["map brake", "in such a climb, brake for rock the map holds within 2 m in a 20 degree cone ahead", "the LiDAR cannot see it, the map saw it earlier"],
  ];
  s.addTable(rows, { x: M, y: 1.45, w: CW, colW: [2.1, 6.1, 3.93], fontSize: 14, color: HEX.ink, border: { type: "solid", color: HEX.grid, pt: 0.75 }, valign: "middle", rowH: [0.42, 0.45, 0.8, 0.62, 0.8, 0.8, 0.75] });
  text(s, "Roof guard on top: descend out of suction when the roof is within 0.8 m; ceiling pull reaches 0.35 g at zero clearance.", M, 6.1, CW, 0.6, { fontSize: 14, color: C.text2 });
  s.addNotes("Speed is the smallest of these caps. Source: side_cap, closing_brake, blind_climb and MAP_BRAKE in agents/team1.py, and the tube brake in the follower.");
}
// 19 backup glossary
{
  const s = titled("Backup", "LIGHT", "Backup: keywords");
  const terms = [
    ["SLAM", "Simultaneous localisation and mapping: estimate pose and map together"],
    ["Odometry drift", "Pose error that grows with distance, turns and time"],
    ["Keyframe", "Stored scan group at a known pose, the node of the pose graph"],
    ["ICP", "Iterative closest point: align two scans; ours matches points to planes"],
    ["Loop closure", "Recognise a place seen before and pull the graph back to it"],
    ["Deskewing", "Undo the motion smear inside one LiDAR sweep using velocity"],
    ["Occupancy grid", "Cells holding the log-odds that space is occupied"],
    ["Frontier", "Border between known free space and unknown space"],
    ["Degeneracy", "A direction no wall constrains, so scan matching cannot see motion along it"],
  ];
  const w = 3.9, g = (CW - 3 * w) / 2, h = 1.6;
  terms.forEach((t, i) => {
    const x = M + (i % 3) * (w + g), y = 1.5 + Math.floor(i / 3) * (h + 0.2);
    card(s, x, y, w, h, "Term " + t[0]);
    text(s, t[0], x + 0.2, y + 0.12, w - 0.4, 0.4, { fontSize: 17, bold: true, color: C.accent2 });
    text(s, t[1], x + 0.2, y + 0.58, w - 0.4, 0.95, { fontSize: 14 });
  });
  s.addNotes("Keyword reference for questions. Each term appears in the SLAM and mapping slides.");
}

(async () => {
  await pres.writeFile({ fileName: OUT });
  await applyTheme(OUT, THEME);
  console.log("written", OUT);
})();
