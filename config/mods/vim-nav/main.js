import { View, div } from "gpui-kit";
import { focused, panes, run, hc, nextCommand } from "herdr";

// tmux vim-tmux-navigator in herdr: ctrl-h/j/k/l moves between panes,
// unless the focused terminal runs (n)vim or fzf, which get the key.
const VIM = /^g?(view|l?n?vim?x?|fzf)(diff)?$/i;
const DIR = { left: "h", down: "j", up: "k", right: "l" };

function wantsKey(p) {
  const words = [p.program?.key, p.program?.name, (p.title || "").split(/\s+/)[0]];
  return words.some((w) => w && VIM.test(w.split("/").pop()));
}

export default class VimNav extends View {
  init(_props, cx) {
    cx.spawn(async (cx) => {
      for (;;) {
        const dir = await nextCommand();
        if (!DIR[dir]) continue;
        const f = focused();
        const p = f?.pane && panes().find((x) => x.pane === f.pane);
        if (p?.terminal && wantsKey(p)) await hc(["keys", p.terminal, `ctrl+${DIR[dir]}`]);
        else run("pane.go", { direction: dir });
      }
    });
  }
  render() { return div(); }
}
