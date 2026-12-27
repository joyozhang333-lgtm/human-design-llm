import { FormEvent, useState } from "react";
import {
  AccountUser, ArchivedChart, sendLoginCode, verifyLoginCode
} from "./api";

export type GuestReference = { chartId: string; claimToken: string };

type AccountPanelProps = {
  user: AccountUser | null;
  archiveEnabled: boolean;
  charts: ArchivedChart[];
  guestReferences: GuestReference[];
  busy: boolean;
  error: string | null;
  onAuthenticated: () => Promise<void>;
  onLogout: () => Promise<void>;
  onRestore: (chartId: string) => Promise<void>;
  onClaim: (reference: GuestReference) => Promise<void>;
};

export function AccountPanel({
  user, archiveEnabled, charts, guestReferences, busy, error,
  onAuthenticated, onLogout, onRestore, onClaim
}: AccountPanelProps) {
  const [open, setOpen] = useState(false);
  const [phone, setPhone] = useState("");
  const [code, setCode] = useState("");
  const [codeSent, setCodeSent] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [formError, setFormError] = useState<string | null>(null);

  if (!archiveEnabled) return null;

  async function sendCode(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setSubmitting(true);
    setFormError(null);
    try {
      await sendLoginCode(phone.trim());
      setCodeSent(true);
    } catch (failure) {
      setFormError(failure instanceof Error ? failure.message : "验证码发送失败，请稍后重试。");
    } finally {
      setSubmitting(false);
    }
  }

  async function verifyCode(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setSubmitting(true);
    setFormError(null);
    try {
      await verifyLoginCode(phone.trim(), code.trim());
      await onAuthenticated();
      setCode("");
      setPhone("");
      setCodeSent(false);
    } catch (failure) {
      setFormError(failure instanceof Error ? failure.message : "登录失败，请检查验证码。");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <section className="account-panel" aria-label="归处账号">
      <div className="account-panel-bar">
        <span>{user ? `归处账号 · ${user.phone ? `尾号 ${user.phone.slice(-4)}` : "已登录"}` : "归处账号"}</span>
        <button type="button" disabled={busy || submitting} onClick={() => setOpen((value) => !value)} aria-expanded={open}>
          {open ? "收起" : user ? "我的内容" : "登录并保存"}
        </button>
      </div>
      {!open && error && <p className="error-text" role="alert">{error}</p>}
      {open && (
        <div className="account-panel-content">
          {user ? (
            <>
              {guestReferences.length > 0 && (
                <div className="account-section">
                  <h2>此设备上的人类图</h2>
                  {guestReferences.map((reference, index) => (
                    <div className="account-row" key={reference.chartId}>
                      <span>未归档人类图 {index + 1}</span>
                      <button type="button" disabled={busy} onClick={() => void onClaim(reference)}>保存到账号</button>
                    </div>
                  ))}
                </div>
              )}
              <div className="account-section">
                <h2>已保存的人类图</h2>
                {charts.length === 0 ? <p>还没有保存的内容。</p> : charts.map((chart) => (
                  <div className="account-row" key={chart.chart_id}>
                    <span>{chart.user_name || "我的人类图"} · {chart.type}</span>
                    <button type="button" disabled={busy} onClick={() => { setOpen(false); void onRestore(chart.chart_id); }}>打开</button>
                  </div>
                ))}
              </div>
              <button type="button" className="account-logout" disabled={busy} onClick={() => void onLogout()}>退出登录</button>
            </>
          ) : (
            <>
              <p>登录后，这里保存的人类图、报告和对话可在以后继续阅读。</p>
              {guestReferences.length > 0 && (
                <div className="account-section">
                  <h2>此设备上的人类图</h2>
                  {guestReferences.map((reference, index) => (
                    <div className="account-row" key={reference.chartId}>
                      <span>人类图 {index + 1}</span>
                      <button type="button" disabled={busy} onClick={() => { setOpen(false); void onRestore(reference.chartId); }}>继续阅读</button>
                    </div>
                  ))}
                </div>
              )}
              <form className="account-login" onSubmit={codeSent ? verifyCode : sendCode}>
                <label htmlFor="account-phone">手机号</label>
                <input id="account-phone" type="tel" inputMode="tel" autoComplete="tel" value={phone} onChange={(event) => setPhone(event.currentTarget.value)} required />
                {codeSent && <>
                  <label htmlFor="account-code">验证码</label>
                  <input id="account-code" inputMode="numeric" autoComplete="one-time-code" value={code} onChange={(event) => setCode(event.currentTarget.value)} required />
                </>}
                <button type="submit" disabled={submitting || busy}>{submitting ? "请稍候…" : codeSent ? "登录" : "获取验证码"}</button>
                {codeSent && <button type="button" className="account-secondary" disabled={submitting || busy} onClick={() => setCodeSent(false)}>更换手机号</button>}
              </form>
            </>
          )}
          {(formError || error) && <p className="error-text" role="alert">{formError || error}</p>}
        </div>
      )}
    </section>
  );
}
