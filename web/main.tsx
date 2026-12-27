import React from "react";
import { createRoot } from "react-dom/client";
import Observatory from "./Observatory";
import "./observatory.css";
import "./visual-workspace.css";
import "./mist-workspace.css";
import "./blue-workspace.css";
import "./observatory-night.css";
import "./studio.css";
import "./desk.css";
import "./morning.css";
import "./networks.css";
import "./field.css";
import "./horizon.css";
import "./study.css";
import "./insight.css";
import "./dawn.css";
import "./casebook.css";
import "./sky-desk.css";
import "./desk-pieces.css";
import "./analysis-focus.css";
class ErrorBoundary extends React.Component<
  { children: React.ReactNode },
  { error: boolean }
> {
  state = { error: false };
  static getDerivedStateFromError() {
    return { error: true };
  }
  render() {
    return this.state.error ? (
      <main className="fatal">
        <h1>页面未能完成显示</h1>
        <p>已保存的复核记录仍在本机。请重新打开页面。</p>
        <button onClick={() => location.reload()}>重新连接</button>
      </main>
    ) : (
      this.props.children
    );
  }
}
createRoot(document.getElementById("root")!).render(
  <ErrorBoundary>
    <Observatory />
  </ErrorBoundary>,
);
