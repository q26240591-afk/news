#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""app.js 스모크 테스트 (V8 + 작은 DOM 흉내).

브라우저 없이 app.js를 그대로 실행해, 5개 화면이 오류 없이 그려지는지와
핵심 문구·숫자가 화면에 들어가는지 확인한다.
실행: python3 work/control-tower/tools/smoke_test.py
"""
import json
import os
import sys

try:
    from py_mini_racer import MiniRacer
except ImportError:  # 테스트 전용 도구
    print("이 테스트는 V8 실행기(py_mini_racer)가 필요합니다:  pip install mini-racer")
    raise SystemExit(0)

HERE = os.path.dirname(os.path.abspath(__file__))
BASE = os.path.dirname(HERE)
DATA = json.load(open(os.path.join(BASE, "data.json"), encoding="utf-8"))
JS = open(os.path.join(BASE, "app.js"), encoding="utf-8").read()

SHIM = r"""
var __data = __DATA__;
var __els = {}, __docH = {}, __winH = {}, __ERRORS = [];

function FakeEl(id){
  this.id = id || "";
  this.innerHTML = "";
  this.textContent = "";
  this.value = "";
  this.attrs = {};
  this._cls = {};
  var cls = this._cls;
  this.classList = {
    add: function(){ for (var i=0;i<arguments.length;i++){ cls[arguments[i]] = 1; } },
    remove: function(){ for (var i=0;i<arguments.length;i++){ delete cls[arguments[i]]; } },
    toggle: function(c, f){
      if (f === true) { cls[c] = 1; return true; }
      if (f === false) { delete cls[c]; return false; }
      if (cls[c]) { delete cls[c]; return false; }
      cls[c] = 1; return true;
    },
    contains: function(c){ return !!cls[c]; }
  };
  this.style = {};
  this.handlers = {};
}
FakeEl.prototype.setAttribute = function(k,v){ this.attrs[k] = String(v); };
FakeEl.prototype.getAttribute = function(k){ return this.attrs[k] === undefined ? null : this.attrs[k]; };
FakeEl.prototype.removeAttribute = function(k){ delete this.attrs[k]; };
FakeEl.prototype.addEventListener = function(e,f){ (this.handlers[e] = this.handlers[e] || []).push(f); };
FakeEl.prototype.appendChild = function(c){ return c; };
FakeEl.prototype.reset = function(){};
FakeEl.prototype.focus = function(){};
FakeEl.prototype.closest = function(){ return null; };
FakeEl.prototype.querySelector = function(){ return new FakeEl(); };
FakeEl.prototype.querySelectorAll = function(){ return []; };

function mkBtn(attr, val){
  var b = new FakeEl("button");
  b.setAttribute(attr, val);
  return b;
}

var document = {
  readyState: "loading",
  title: "",
  documentElement: new FakeEl("html"),
  body: new FakeEl("body"),
  head: new FakeEl("head"),
  get: function(id){ if (!__els[id]) { __els[id] = new FakeEl(id); } return __els[id]; },
  querySelector: function(sel){
    if (sel.charAt(0) === "#") { return document.get(sel.slice(1).split(" ")[0].split(",")[0]); }
    return new FakeEl(sel);
  },
  querySelectorAll: function(sel){
    if (sel === "#themeBtn, #themeBtnM") { return [document.get("themeBtn"), document.get("themeBtnM")]; }
    if (sel === ".segmented button") {
      if (!window.__seg) {
        window.__seg = [mkBtn("data-tab", "2027"), mkBtn("data-tab", "2026")];
      }
      return window.__seg;
    }
    if (sel === ".cat") {
      if (!window.__cats) {
        var cats = ["전체"];
        for (var i = 0; i < __data.products2027.length; i++) {
          if (cats.indexOf(__data.products2027[i].category) < 0) { cats.push(__data.products2027[i].category); }
        }
        window.__cats = cats.map(function (c) { return mkBtn("data-cat", c); });
      }
      return window.__cats;
    }
    if (sel === "#dots i") { return []; }
    return [];
  },
  createElement: function(t){ return new FakeEl(t); },
  addEventListener: function(e,f){ (__docH[e] = __docH[e] || []).push(f); }
};

var window = {
  location: { hash: "" },
  addEventListener: function(e,f){ (__winH[e] = __winH[e] || []).push(f); },
  setTimeout: function(fn){ try { fn(); } catch (e) { __ERRORS.push("timeout: " + e); } return 0; },
  scrollTo: function(){},
  matchMedia: function(){ return { matches: false }; }
};
var history = { replaceState: function(a, b, url){ if (url) { window.location.hash = url; } } };

var __store = {}, __session = {};
function makeStorage(store){
  return {
    getItem: function(k){ return Object.prototype.hasOwnProperty.call(store, k) ? store[k] : null; },
    setItem: function(k, v){ store[k] = String(v); },
    removeItem: function(k){ delete store[k]; }
  };
}
var localStorage = makeStorage(__store);
var sessionStorage = makeStorage(__session);

function fetch(url){
  return Promise.resolve({ ok: true, status: 200, json: function(){ return Promise.resolve(__data); } });
}
"""


def main():
    ctx = MiniRacer()
    ctx.eval(SHIM.replace("__DATA__", json.dumps(DATA, ensure_ascii=False)))
    try:
        ctx.eval(JS)
    except Exception as e:  # noqa: BLE001
        print("!! app.js 실행 예외:", type(e).__name__, e)
        return 1

    # DOMContentLoaded 를 흉내내 start()를 실제로 돌린다
    ctx.eval("(function(){ var hs = __docH.DOMContentLoaded || []; for (var i=0;i<hs.length;i++){ hs[i](); } })();")

    def js(expr):
        return ctx.eval(expr)

    errs = js("__ERRORS.length ? __ERRORS.join(' | ') : ''")
    if errs:
        print("!! 실행 중 오류:", errs)
        return 1

    view = js("document.get('view').innerHTML")
    print("홈 렌더 길이:", len(view))
    ok = True
    for needle in ["다가오는 일정", "김대리가 챙기는 일", "2027 공급가표 품목",
                   "뽕잎떡 맡기기", "친환경연합회 2박3일 부산", "이번 주 일정",
                   "규격 %d개" % len(DATA["products2027"])]:
        hit = needle in view
        ok = ok and hit
        print("   ", "OK " if hit else "없음", needle)
    print("  제목:", js("document.get('pageTitle').textContent"))
    print("  배지(일정):", js("document.get('badgeEvents').textContent"))
    print("  배지(문서):", js("document.get('badgeDocs').textContent"))
    print("  갱신문구:", js("document.get('stampText').textContent"))
    print("  잠금해제 클래스:", js("document.documentElement.classList.contains('is-unlocked')"))

    print("\n화면 이동:")
    for route in ["calendar", "docs", "price", "system", "home"]:
        js("document.get('view').innerHTML = '';")
        js("window.location.hash = '#%s';" % route)
        try:
            js("(function(){ var hs = __winH.hashchange || []; for (var i=0;i<hs.length;i++) hs[i](); })();")
        except Exception as e:  # noqa: BLE001
            print("  !! %s 이동 실패: %s" % (route, e))
            return 1
        html = js("document.get('view').innerHTML")
        print("  %-9s len=%5d  title=%s" % (route, len(html), js("document.get('pageTitle').textContent")))
        if len(html) < 200:
            print("  !! 화면이 비었습니다:", route)
            return 1

    js("window.location.hash='#price'; (function(){ var hs = __winH.hashchange || []; for (var i=0;i<hs.length;i++) hs[i](); })();")
    price = js("document.get('view').innerHTML")
    for needle in ["42,610", "46,600", "20,160", "58,000", "200,000", "2027년 공급가표", "확인 대기"]:
        hit = needle in price
        ok = ok and hit
        print("  단가:", "OK " if hit else "없음", needle)
    rows27 = price.count("<tr>") - 1
    print("  표 행 수:", rows27, "(data.json: %d)" % len(DATA["products2027"]))
    ok = ok and rows27 == len(DATA["products2027"])

    print("\n탭·필터 동작:")
    js("window.__seg[1].handlers.click[0]();")     # 2026년 탭
    html26 = js("document.get('view').innerHTML")
    rows26 = html26.count("<tr>") - 1
    print("  2026 탭 행 수:", rows26, "| 2026년 고구마 단가표:", "2026년 고구마 단가표" in html26)
    ok = ok and rows26 == len(DATA["products2026"])
    js("window.__seg[0].handlers.click[0]();")     # 2027년 탭
    js("window.__cats[3].handlers.click[0]();")    # 네 번째 분류
    filtered = js("document.get('view').innerHTML")
    print("  분류 필터 행 수:", filtered.count("<tr>") - 1, "| pressed:", js("window.__cats[3].getAttribute('data-cat')"))
    js("window.__cats[0].handlers.click[0]();")
    print("  전체로 되돌린 행 수:", js("document.get('view').innerHTML").count("<tr>") - 1)
    print("\n잠금 계산:")
    got = js("(function(){var h=0x811c9dc5;var s='myeongnang-kim-2026|1234|kim';for(var i=0;i<s.length;i++){h^=s.charCodeAt(i);h=(Math.imul(h,0x01000193))>>>0;}return ('0000000'+h.toString(16)).slice(-8);})()")
    print("  화면 계산:", got, "| data.json:", DATA["meta"]["pin"]["hash"], "| 일치:", got == DATA["meta"]["pin"]["hash"])

    print("\n결과:", "통과" if ok else "확인 필요")
    return 0


if __name__ == "__main__":
    sys.exit(main())
