import { useEffect, useRef } from "react";
import { useSearchParams, useNavigate } from "react-router-dom";
import { api } from "../lib/api";

const MS_SESSION_KEY = "meetingiq_ms_session";

export default function AuthCallback() {
  const [searchParams] = useSearchParams();
  const navigate = useNavigate();
  const exchangedRef = useRef(false);

  useEffect(() => {
    if (exchangedRef.current) {
      return;
    }

    const oauthError = searchParams.get("error");
    if (oauthError) {
      const description = searchParams.get("error_description") || oauthError;
      navigate(`/calendar?error=${encodeURIComponent(description)}`, {
        replace: true,
      });
      return;
    }

    const code = searchParams.get("code");
    if (!code) {
      // No code in URL, redirect to home or show error
      navigate("/calendar?error=missing_code", { replace: true });
      return;
    }

    exchangedRef.current = true;

    // Send code to backend to exchange for tokens
    api
      .post("/auth/exchange-token", { code })
      .then((response) => {
        const sessionId = response?.data?.session_id;
        if (sessionId) {
          localStorage.setItem(MS_SESSION_KEY, sessionId);
        }
        // On success, redirect to calendar page
        navigate("/calendar?connected=1", { replace: true });
      })
      .catch((error) => {
        const detail = error?.response?.data?.detail || "exchange_failed";
        // On error, redirect with error
        navigate(`/calendar?error=${encodeURIComponent(detail)}`, {
          replace: true,
        });
      });
  }, [searchParams, navigate]);

  return <div>Connecting Microsoft Account...</div>;
}
