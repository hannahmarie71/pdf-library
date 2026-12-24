/* The page is written for a Mac keyboard; on Windows the same keys have other names. */
export const MAC = /Mac/.test(navigator.platform);
export const keys = (s) => (MAC || !s ? s : s.replace(/⌘-/g, "Ctrl-").replace(/⇧-/g, "Shift-").replace(/⌘\s?/g, "Ctrl+").replace(/⌥\s?/g, "Alt+").replace(/⇧\s?/g, "Shift+").replace(/\bFinder\b/g, "Explorer"));
export const adds = (e) => (MAC ? e.metaKey : e.ctrlKey);      // takes one more to those already chosen
if (!MAC) {
  document.documentElement.classList.add("windows");
  for (const el of document.querySelectorAll("[title]")) el.title = keys(el.title);
  const walk = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  while (walk.nextNode()) if (/[⌘⌥⇧]|Finder/.test(walk.currentNode.data)) walk.currentNode.data = keys(walk.currentNode.data);
}
