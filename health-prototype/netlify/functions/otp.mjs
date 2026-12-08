import crypto from "node:crypto";

const json = (data, status = 200) =>
  new Response(JSON.stringify(data), {
    status,
    headers: { "Content-Type": "application/json" }
  });

function signPayload(payload, secret) {
  const b64 = Buffer.from(JSON.stringify(payload)).toString("base64url");
  const sig = crypto.createHmac("sha256", secret).update(b64).digest("base64url");
  return `${b64}.${sig}`;
}

function verifyToken(token, secret) {
  const [b64, sig] = (token || "").split(".");
  if (!b64 || !sig) return null;
  const expected = crypto.createHmac("sha256", secret).update(b64).digest("base64url");
  if (!crypto.timingSafeEqual(Buffer.from(sig), Buffer.from(expected))) return null;
  return JSON.parse(Buffer.from(b64, "base64url").toString("utf8"));
}

export default async (req) => {
  if (req.method !== "POST") return json({ error: "Method not allowed" }, 405);

  let body = {};
  try {
    body = await req.json();
  } catch {
    return json({ error: "Invalid JSON body" }, 400);
  }

  const secret =
    (typeof Netlify !== "undefined" && Netlify.env?.get("OTP_SECRET")) ||
    process.env.OTP_SECRET ||
    "medimate-arise-snist-otp-secret-change-in-prod";

  if (body.action === "send") {
    const email = String(body.email || "").trim();
    const mobile = String(body.mobile || "").trim();
    const name = String(body.name || "User").trim();
    if (!email || !mobile) return json({ error: "Email and mobile are required" }, 400);

    const otp = String(crypto.randomInt(100000, 999999));
    const otpHash = crypto.createHmac("sha256", secret).update(`${email}:${mobile}:${otp}`).digest("hex");
    const token = signPayload({ email, mobile, otpHash, exp: Date.now() + 10 * 60 * 1000 }, secret);

    const channels = [];

    // 1) Real Internet Email OTP via Resend (set RESEND_API_KEY in Netlify Environment Variables)
    const resendKey = (typeof Netlify !== "undefined" && Netlify.env?.get("RESEND_API_KEY")) || process.env.RESEND_API_KEY;
    const resendFrom = (typeof Netlify !== "undefined" && Netlify.env?.get("RESEND_FROM")) || process.env.RESEND_FROM || "MediMate <onboarding@resend.dev>";
    if (resendKey) {
      const r = await fetch("https://api.resend.com/emails", {
        method: "POST",
        headers: { Authorization: `Bearer ${resendKey}`, "Content-Type": "application/json" },
        body: JSON.stringify({
          from: resendFrom,
          to: [email],
          subject: `MediMate Verification OTP: ${otp}`,
          html: `<p>Hello <b>${name}</b>,</p><p>Your MediMate verification OTP is <strong style="font-size:22px;letter-spacing:3px">${otp}</strong>.</p><p>Valid for 10 minutes.</p>`
        })
      });
      if (r.ok) channels.push("email");
    }

    // 2) Real Internet SMS OTP via Fast2SMS (India) or Twilio
    const fast2smsKey = (typeof Netlify !== "undefined" && Netlify.env?.get("FAST2SMS_API_KEY")) || process.env.FAST2SMS_API_KEY;
    const digits = mobile.replace(/\D/g, "").slice(-10);
    if (fast2smsKey && digits.length === 10) {
      const smsRes = await fetch("https://www.fast2sms.com/dev/bulkV2", {
        method: "POST",
        headers: { authorization: fast2smsKey, "Content-Type": "application/json" },
        body: JSON.stringify({
          route: "q",
          message: `Your MediMate login OTP is ${otp}. Valid for 10 minutes.`,
          language: "english",
          numbers: digits
        })
      });
      if (smsRes.ok) channels.push("sms");
    }

    const twilioSid = (typeof Netlify !== "undefined" && Netlify.env?.get("TWILIO_ACCOUNT_SID")) || process.env.TWILIO_ACCOUNT_SID;
    const twilioTok = (typeof Netlify !== "undefined" && Netlify.env?.get("TWILIO_AUTH_TOKEN")) || process.env.TWILIO_AUTH_TOKEN;
    const twilioFrom = (typeof Netlify !== "undefined" && Netlify.env?.get("TWILIO_FROM")) || process.env.TWILIO_FROM;
    if (twilioSid && twilioTok && twilioFrom) {
      const form = new URLSearchParams({
        To: mobile.startsWith("+") ? mobile : `+91${digits}`,
        From: twilioFrom,
        Body: `Your MediMate login OTP is ${otp}. Valid for 10 minutes.`
      });
      const twRes = await fetch(`https://api.twilio.com/2010-04-01/Accounts/${twilioSid}/Messages.json`, {
        method: "POST",
        headers: {
          Authorization: "Basic " + Buffer.from(`${twilioSid}:${twilioTok}`).toString("base64"),
          "Content-Type": "application/x-www-form-urlencoded"
        },
        body: form.toString()
      });
      if (twRes.ok) channels.push("sms");
    }

    if (channels.length === 0) {
      return json({ ok: false, reason: "no_gateway_configured", token }, 200);
    }
    return json({ ok: true, channels, token }, 200);
  }

  if (body.action === "verify") {
    const email = String(body.email || "").trim();
    const mobile = String(body.mobile || "").trim();
    const otp = String(body.otp || "").trim();
    const payload = verifyToken(body.token, secret);
    if (!payload) return json({ ok: false, error: "Invalid OTP session" }, 400);
    if (Date.now() > payload.exp) return json({ ok: false, error: "OTP expired" }, 400);
    const otpHash = crypto.createHmac("sha256", secret).update(`${email}:${mobile}:${otp}`).digest("hex");
    if (otpHash !== payload.otpHash) return json({ ok: false, error: "Incorrect OTP" }, 400);
    return json({ ok: true, verified: true }, 200);
  }

  return json({ error: "Unknown action" }, 400);
};
