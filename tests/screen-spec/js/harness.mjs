// viewer.js를 jsdom에서 돌리는 도우미. 렌더 결과 HTML은 render_fixtures.py가 한 번만 만든다.
import { execFileSync } from "node:child_process";
import { mkdtempSync, readFileSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { JSDOM, VirtualConsole } from "jsdom";

const HERE = dirname(fileURLToPath(import.meta.url));
const NAMES = ["inspect.html", "first.html", "missing.html", "diff.html", "list.html", "index.html", "removed.html", "moved.html", "overlay.html", "overlay-removed.html"];
const NARROW_QUERY = "(max-width: 1099px)";

let cached = null;

// 다음 hashchange를 기다린다. 클릭 전에 불러 두고 클릭 뒤에 await 한다
export const nextHash = (w) => new Promise((r) => w.addEventListener("hashchange", r, { once: true }));

// 픽스처 이름 → 경로. run.mjs가 넘긴 폴더(SS_FIXTURES)를 쓰고, 파일 하나만 직접 돌리면 여기서 그린다
export function fixtures() {
  if (!cached) {
    cached = new Promise((resolve) => {
      const shared = process.env.SS_FIXTURES;
      if (shared) {
        resolve(Object.fromEntries(NAMES.map((n) => [n, join(shared, n)])));
        return;
      }
      const dir = mkdtempSync(join(tmpdir(), "ss-js-fixtures-"));
      process.on("exit", () => rmSync(dir, { recursive: true, force: true }));
      execFileSync(process.env.PYTHON || "python3", [join(HERE, "render_fixtures.py"), dir], { stdio: ["ignore", "ignore", "inherit"] });
      resolve(Object.fromEntries(NAMES.map((n) => [n, join(dir, n)])));
    });
  }
  return cached;
}

// matchMedia 대역. NARROW_QUERY만 narrow를 따르고, 나머지 조건은 늘 false다
function stubMatchMedia(w, state) {
  const lists = [];
  w.matchMedia = (query) => {
    const listeners = new Set();
    const mql = {
      media: query,
      get matches() { return query === NARROW_QUERY ? state.narrow : false; },
      onchange: null,
      addEventListener(type, fn) { if (type === "change") listeners.add(fn); },
      removeEventListener(type, fn) { if (type === "change") listeners.delete(fn); },
      addListener(fn) { listeners.add(fn); },
      removeListener(fn) { listeners.delete(fn); },
      dispatchEvent(ev) {
        if (typeof mql.onchange === "function") mql.onchange.call(mql, ev);
        for (const fn of [...listeners]) fn.call(mql, ev);
        return true;
      },
    };
    lists.push(mql);
    return mql;
  };
  return lists;
}

// #ss-data JSON을 data(obj)로 고친 HTML. 스크립트 안이라 "</"는 "<\/"로 다시 쓴다
function editData(html, data) {
  const open = '<script type="application/json" id="ss-data">';
  const start = html.indexOf(open);
  if (start < 0) throw new Error("no #ss-data");
  const from = start + open.length;
  const to = html.indexOf("</script>", from);
  const obj = JSON.parse(html.slice(from, to));
  data(obj);
  return html.slice(0, from) + JSON.stringify(obj).replace(/<\//g, "<\\/") + html.slice(to);
}

// name 픽스처를 열고 페이지 스크립트를 돌린다. hash는 "#" 없이 준다. setup(window)은 스크립트가 돌기 전에 불린다(배치 대역 등)
// data(obj)는 페이지 데이터(#ss-data)를 열기 전에 고친다(픽스처에 없는 값을 시험할 때)
export async function open(name, { hash = "", narrow = false, hover = false, setup = null, data = null } = {}) {
  const paths = await fixtures();
  if (!paths[name]) throw new Error("unknown fixture: " + name);
  const raw = readFileSync(paths[name], "utf-8");
  const html = data ? editData(raw, data) : raw;
  const state = { narrow };
  let lists = [];
  // 스크립트 예외는 jsdom이 삼키므로 모아 두었다가 실패로 올린다
  const errors = [];
  const virtualConsole = new VirtualConsole();
  virtualConsole.on("jsdomError", (e) => errors.push(e));
  const dom = new JSDOM(html, {
    runScripts: "dangerously",
    virtualConsole,
    // http: 이유: jsdom은 file: URL에서 history.replaceState를 거부한다(실제 브라우저는 해시만 바꾸는 replaceState를 허용)
    url: "http://fixture.test/" + name + (hash ? "#" + hash : ""),
    beforeParse(w) {
      lists = stubMatchMedia(w, state);
      w.Element.prototype.scrollIntoView = () => {};
      if (setup) setup(w);
    },
  });
  if (errors.length) throw errors[0];
  const { window } = dom;
  const { document } = window;
  if (hover) {
    const stage = document.querySelector(".ss-stage");
    if (!stage) throw new Error("no .ss-stage in " + name);
    const original = stage.matches.bind(stage);
    stage.matches = (sel) => (sel === ":hover" ? true : original(sel));
  }
  // open 뒤 이벤트 처리기에서 난 예외도 jsdom은 호출자에게 던지지 않는다. 보낸 뒤 모인 오류를 던지고 비운다
  function check() {
    if (!errors.length) return;
    const msgs = errors.map((e) => (e.detail && e.detail.stack) || e.message);
    errors.length = 0;
    throw new Error("viewer script error:\n" + msgs.join("\n"));
  }
  return {
    window,
    document,
    body: document.body,
    // 창 폭이 NARROW_QUERY 경계를 넘은 것처럼 matches를 바꾸고, 바뀌었으면 change를 보낸다
    setNarrow(on) {
      if (state.narrow === Boolean(on)) return;
      state.narrow = Boolean(on);
      for (const mql of lists) {
        if (mql.media !== NARROW_QUERY) continue;
        const ev = new window.Event("change");
        Object.defineProperties(ev, { matches: { value: state.narrow }, media: { value: mql.media } });
        mql.dispatchEvent(ev);
      }
      check();
    },
    click(el) {
      el.dispatchEvent(new window.MouseEvent("click", { bubbles: true, cancelable: true }));
      check();
    },
    // target(기본 document)에 keydown을 보내고 그 이벤트를 돌려준다(defaultPrevented 확인용). up이면 keyup도 보낸다
    key(k, { up = false, target } = {}) {
      const to = target || document;
      const down = new window.KeyboardEvent("keydown", { key: k, bubbles: true, cancelable: true });
      to.dispatchEvent(down);
      if (up) to.dispatchEvent(new window.KeyboardEvent("keyup", { key: k, bubbles: true, cancelable: true }));
      check();
      return down;
    },
  };
}
