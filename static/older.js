/* What pdf.js expects and the web engine of older macOS versions (13.3 to 14.3) doesn't have yet. */
if (!Promise.withResolvers) Promise.withResolvers = function () {
  let resolve, reject;
  const promise = new this((ok, no) => { resolve = ok; reject = no; });
  return { promise, resolve, reject };
};
if (!Promise.try) Promise.try = function (f, ...args) { return new this((ok) => ok(f(...args))); };
if (!AbortSignal.any) AbortSignal.any = (signals) => {
  const c = new AbortController(), list = [...signals], done = list.find((s) => s.aborted);
  if (done) c.abort(done.reason);
  else for (const s of list) s.addEventListener("abort", () => c.abort(s.reason), { once: true, signal: c.signal });
  return c.signal;
};
