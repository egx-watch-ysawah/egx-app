// A lazily loaded chunk can fail to arrive: a deploy deletes the chunk names an older cached app.js still asks for,
// or the connection drops mid-load. React drops the whole route when that happens, so every lazy piece sits inside
// this guard: the failed area says so in its own place and offers a retry that clears the stale caches first.
import React from 'react';
export class LazyGuard extends React.Component<any, { failed: boolean }> {
  state = { failed: false };
  static getDerivedStateFromError() { return { failed: true }; }
  retry = () => {
    const reload = () => { try { location.reload(); } catch (e) {} };
    try {
      const c: any = (window as any).caches;
      if (c && c.keys) { c.keys().then((ks: string[]) => Promise.all(ks.map(k => c.delete(k)))).then(reload).catch(reload); return; }
    } catch (e) {}
    reload();
  };
  render() {
    if (this.state.failed) return <div className="gd-sum" role="alert" data-lazyfail="1">
      <p>الجزء ده من الصفحة ما نزلش.</p>
      <button type="button" className="btn" onClick={this.retry}>حمّل تاني</button>
    </div>;
    return this.props.children;
  }
}
