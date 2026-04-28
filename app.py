from flask import Flask, request, jsonify
from flask_cors import CORS
from datetime import datetime
import smtplib
import json
import os
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart

app = Flask(__name__)
CORS(app)

# ─────────────────────────────────────────
# CONFIG — set these in Render environment variables
# ─────────────────────────────────────────
EMAIL_FROM    = os.environ.get("EMAIL_FROM", "")
EMAIL_TO      = os.environ.get("EMAIL_TO", "")
EMAIL_PASS    = os.environ.get("EMAIL_PASS", "")
SMTP_HOST     = os.environ.get("SMTP_HOST", "smtp.gmail.com")
SMTP_PORT     = int(os.environ.get("SMTP_PORT", "587"))
WEBHOOK_TOKEN = os.environ.get("WEBHOOK_TOKEN", "pts_secret_2024")

# In-memory alert log (resets on redeploy — fine for now)
alerts = []

# ─────────────────────────────────────────
# SEND EMAIL
# ─────────────────────────────────────────
def send_email(subject, body):
    if not EMAIL_FROM or not EMAIL_TO or not EMAIL_PASS:
        print("Email not configured — skipping")
        return False
    try:
        msg = MIMEMultipart("alternative")
        msg["Subject"] = subject
        msg["From"]    = EMAIL_FROM
        msg["To"]      = EMAIL_TO

        html = f"""
        <html><body style="font-family:Arial,sans-serif;background:#060a0f;color:#e8f0ff;padding:20px;">
        <div style="max-width:500px;margin:0 auto;background:#0d1520;border-radius:12px;padding:24px;border:1px solid #1e3a5f;">
            <h2 style="color:{'#00ff88' if 'CALL' in subject else '#ff3d5a'};margin:0 0 16px">
                {'📈 CALL SETUP TRIGGERED' if 'CALL' in subject else '📉 PUT SETUP TRIGGERED'}
            </h2>
            <p style="font-size:18px;font-weight:bold;">{body}</p>
            <hr style="border-color:#1e3a5f;margin:16px 0">
            <p style="color:#5a7a9a;font-size:12px;">Prime Trend Spotter Alert System<br>{datetime.now().strftime('%Y-%m-%d %H:%M:%S')} UTC</p>
            <p style="color:#5a7a9a;font-size:11px;">Remember: Buy 1-2 strike ITM option, 45+ days expiry, risk max 5% of account</p>
        </div>
        </body></html>
        """
        msg.attach(MIMEText(html, "html"))

        with smtplib.SMTP(SMTP_HOST, SMTP_PORT) as server:
            server.starttls()
            server.login(EMAIL_FROM, EMAIL_PASS)
            server.sendmail(EMAIL_FROM, EMAIL_TO, msg.as_string())
        print(f"Email sent: {subject}")
        return True
    except Exception as e:
        print(f"Email error: {e}")
        return False

# ─────────────────────────────────────────
# WEBHOOK ENDPOINT
# ─────────────────────────────────────────
@app.route("/webhook", methods=["POST"])
def webhook():
    # Optional token check
    token = request.args.get("token", "")
    if WEBHOOK_TOKEN and token != WEBHOOK_TOKEN:
        return jsonify({"error": "Unauthorized"}), 401

    data = request.get_json(silent=True) or {}
    raw  = request.get_data(as_text=True)

    # Parse the message
    message = data.get("message", raw or "Alert received")
    ticker  = data.get("ticker", "UNKNOWN")
    price   = data.get("price", "")
    
    # Try to detect signal type from message
    signal_type = "CALL" if "CALL" in message.upper() else "PUT" if "PUT" in message.upper() else "ALERT"
    
    # Build alert record
    alert = {
        "id":        len(alerts) + 1,
        "time":      datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "ticker":    ticker,
        "type":      signal_type,
        "message":   message,
        "price":     price,
    }
    alerts.insert(0, alert)  # newest first
    if len(alerts) > 100:    # keep last 100
        alerts.pop()

    print(f"Alert received: {alert}")

    # Send email
    subject = f"🟢 CALL SETUP: {ticker}" if signal_type == "CALL" else f"🔴 PUT SETUP: {ticker}"
    send_email(subject, message)

    return jsonify({"status": "ok", "alert": alert}), 200

# ─────────────────────────────────────────
# DASHBOARD
# ─────────────────────────────────────────
@app.route("/")
def dashboard():
    alerts_html = ""
    for a in alerts[:50]:
        color  = "#00ff88" if a["type"] == "CALL" else "#ff3d5a"
        emoji  = "📈" if a["type"] == "CALL" else "📉"
        alerts_html += f"""
        <div style="background:#0d1520;border:1px solid #1e3a5f;border-left:4px solid {color};
                    border-radius:8px;padding:14px 18px;margin-bottom:10px;display:flex;
                    justify-content:space-between;align-items:center;">
            <div>
                <span style="color:{color};font-weight:700;font-size:14px;">{emoji} {a['type']} — {a['ticker']}</span>
                <p style="color:#5a7a9a;font-size:12px;margin:4px 0 0">{a['message']}</p>
            </div>
            <div style="text-align:right">
                <span style="color:#5a7a9a;font-size:11px;">{a['time']}</span>
            </div>
        </div>
        """

    if not alerts_html:
        alerts_html = """
        <div style="text-align:center;padding:40px;color:#5a7a9a;">
            <div style="font-size:48px;margin-bottom:12px">📡</div>
            <p>Waiting for alerts from TradingView...</p>
            <p style="font-size:12px;margin-top:8px">Alerts will appear here when Prime Trend Spotter signals are triggered</p>
        </div>
        """

    return f"""
    <!DOCTYPE html>
    <html>
    <head>
        <title>Prime Trend Spotter — Alert Dashboard</title>
        <meta http-equiv="refresh" content="30">
        <style>
            * {{ margin:0;padding:0;box-sizing:border-box; }}
            body {{ background:#060a0f;color:#e8f0ff;font-family:'Courier New',monospace;padding:20px; }}
            .header {{ max-width:800px;margin:0 auto 24px;display:flex;justify-content:space-between;align-items:center; }}
            .logo {{ font-size:20px;font-weight:700; }}
            .logo span {{ color:#00ff88; }}
            .badge {{ background:rgba(0,255,136,0.1);color:#00ff88;border:1px solid rgba(0,255,136,0.3);
                      padding:4px 10px;border-radius:6px;font-size:11px; }}
            .stats {{ max-width:800px;margin:0 auto 20px;display:grid;grid-template-columns:repeat(3,1fr);gap:12px; }}
            .stat {{ background:#0d1520;border:1px solid #1e3a5f;border-radius:8px;padding:14px;text-align:center; }}
            .stat-val {{ font-size:24px;font-weight:700;margin-bottom:4px; }}
            .stat-lbl {{ color:#5a7a9a;font-size:11px;text-transform:uppercase;letter-spacing:1px; }}
            .alerts {{ max-width:800px;margin:0 auto; }}
            .section-title {{ color:#5a7a9a;font-size:11px;text-transform:uppercase;letter-spacing:2px;margin-bottom:12px; }}
        </style>
    </head>
    <body>
        <div class="header">
            <div class="logo">Prime <span>Trend</span> Spotter</div>
            <span class="badge">● LIVE DASHBOARD</span>
        </div>
        <div class="stats">
            <div class="stat">
                <div class="stat-val" style="color:#00ff88">{sum(1 for a in alerts if a['type']=='CALL')}</div>
                <div class="stat-lbl">Call Signals</div>
            </div>
            <div class="stat">
                <div class="stat-val" style="color:#ff3d5a">{sum(1 for a in alerts if a['type']=='PUT')}</div>
                <div class="stat-lbl">Put Signals</div>
            </div>
            <div class="stat">
                <div class="stat-val" style="color:#3d8bff">{len(alerts)}</div>
                <div class="stat-lbl">Total Alerts</div>
            </div>
        </div>
        <div class="alerts">
            <div class="section-title">Recent Alerts (auto-refreshes every 30s)</div>
            {alerts_html}
        </div>
    </body>
    </html>
    """

# ─────────────────────────────────────────
# ALERTS API (for browser polling)
# ─────────────────────────────────────────
@app.route("/alerts")
def get_alerts():
    return jsonify(alerts[:50])

@app.route("/health")
def health():
    return jsonify({"status": "ok", "alerts": len(alerts)})

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port, debug=False)
