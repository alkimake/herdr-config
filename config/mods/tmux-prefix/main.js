// tmux's C-b prefix table for Herdr. ctrl-b opens this popup ("mod.open:tmux-prefix");
// the next key runs the tmux-equivalent command, any other key or Esc cancels.
// Tabs are tmux windows, spaces are tmux sessions. Digits follow Herdr's tab numbers (1 = first).

import { View, div } from "gpui-kit";
import { h_flex } from "gpui-base";
import { run, props, closeOverlay, theme, focused, hc } from "herdr";

const go = (direction) => ["pane.go", { direction }];
const TABLE = {
  c: ["tab.new", {}],
  n: ["tab.next", {}],
  p: ["tab.prev", {}],
  ",": ["tab.rename", {}],
  "&": ["tab.close", {}],
  "%": ["pane.split", { direction: "right" }],
  '"': ["pane.split", { direction: "down" }],
  x: ["pane.close", {}],
  z: ["pane.zoom", {}],
  "{": ["pane.swap", { direction: "left" }],
  "}": ["pane.swap", { direction: "right" }],
  left: go("left"), right: go("right"), up: go("up"), down: go("down"),
  h: go("left"), j: go("down"), k: go("up"), l: go("right"),
  "(": ["space.prev", {}],
  ")": ["space.next", {}],
  $: ["space.rename", {}],
  s: ["mod.open", { name: "picker" }],
  w: ["mod.open", { name: "picker" }],
  ":": ["app.palette", {}],
  "?": ["app.help", {}],
};
for (let d = 1; d <= 9; d++) TABLE[String(d)] = ["tab.select", { index: d }];
TABLE["0"] = ["tab.select", { index: 10 }];

const HINT = [["c", "new tab"], ["n p", "next/prev"], ["1-9", "tab"], ["% \"", "split"],
  ["x", "close"], ["z", "zoom"], ["←↑↓→", "move"], ["( )", "space"], ["s", "picker"], ["?", "all"]];

export default class TmuxPrefix extends View {
  init(_props, cx) {
    this.terminal = focused()?.terminal ?? null;
    this.handle = cx.focus_handle();
    this.handle.focus();
  }

  dispatch(e) {
    const overlay = props().overlay;
    if (e.keystroke === "ctrl-b") {
      closeOverlay(overlay);
      if (this.terminal) hc(["keys", this.terminal, "ctrl+b"]);
      return;
    }
    const mods = e.modifiers ?? {};
    const name = e.key.length > 1 ? e.key : (e.key_char ?? e.key);
    const cmd = (mods.control || mods.alt || mods.platform) ? null : TABLE[name];
    if (["shift", "control", "alt", "platform"].includes(e.key)) return false; // a modifier on its own
    closeOverlay(overlay);
    if (cmd) run(cmd[0], cmd[1]);
    return true;
  }

  render() {
    const t = theme();
    return h_flex().id("tmux-prefix").track_focus(this.handle)
      .on_key_down((e, cx) => { if (this.dispatch(e) !== false) cx.stop_propagation(); })
      .size_full().px(12).gap(14).items_center().bg(t.popover).text_size(12)
      .child(div().px(6).rounded(4).bg(t.accent).text_color(t.accent_foreground).font_semibold().child("C-b"))
      .children(HINT.map(([k, what]) => h_flex().gap(4)
        .child(div().text_color(t.foreground).font_semibold().child(k))
        .child(div().text_color(t.muted).child(what))));
  }
}
