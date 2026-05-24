import { useEffect, useMemo, useState } from "react";
import carPreviewImage from "../assets/car-preview.png";

export default function AuthCarShowcase() {
  const [activeSurfaceIndex, setActiveSurfaceIndex] = useState(0);
  const [surfaceVisible, setSurfaceVisible] = useState(true);

  const surfaceLayers = useMemo(() => {
    const modules = import.meta.glob("../assets/surfaces/*.png", {
      eager: true,
      import: "default",
    });

    return Object.entries(modules)
      .sort(([a], [b]) => a.localeCompare(b))
      .filter(([path]) => !path.includes("grouped_preview"))
      .map(([path, url]) => {
        const fileName = path.split("/").pop()?.replace(".png", "") || "part";
        const title = fileName.replace(/_/g, " ");
        const match = path.match(/surface_(\d+)_full/i);
        return {
          id: match?.[1] || fileName,
          title,
          url,
        };
      });
  }, []);

  const activeSurface = surfaceLayers[activeSurfaceIndex] || null;

  const [activityCode, setActivityCode] = useState("");
  const [isAnimating, setIsAnimating] = useState(true);

  useEffect(() => {
    let intervalId = null;

    const updateCode = () => {
      const left = `${Math.floor(Math.random() * 900 + 100)}`;
      const mid = Math.random().toString(36).slice(2, 3);
      const right = Math.random().toString(36).slice(2, 8);
      setActivityCode(`${left}/${mid}/${right}`);
    };

    const start = (delayMs) => {
      if (intervalId) {
        window.clearInterval(intervalId);
        intervalId = null;
      }
      updateCode();
      intervalId = window.setInterval(updateCode, delayMs);
    };

    const handleVisibility = () => {
      if (document.visibilityState === "visible") {
        start(150);
        setIsAnimating(true);
      } else {
        start(1200);
        setIsAnimating(false);
      }
    };

    handleVisibility();
    document.addEventListener("visibilitychange", handleVisibility);

    return () => {
      if (intervalId) {
        window.clearInterval(intervalId);
      }
      document.removeEventListener("visibilitychange", handleVisibility);
    };
  }, []);

  useEffect(() => {
    if (!surfaceLayers.length) {
      return undefined;
    }

    const fadeDuration = 3200;
    const holdDuration = 2200;

    const cycleId = window.setInterval(() => {
      setSurfaceVisible(false);
      window.setTimeout(() => {
        setActiveSurfaceIndex((current) => (current + 1) % surfaceLayers.length);
        setSurfaceVisible(true);
      }, fadeDuration);
    }, fadeDuration + holdDuration);

    return () => window.clearInterval(cycleId);
  }, [surfaceLayers]);

  return (
    <div className="auth-car-shell" aria-hidden="true">
      <div className="auth-car-info-chip">
        <span className="chip-label">Active Surface</span>
        <strong className="chip-value">{activeSurface?.title || "part"}</strong>
        <span className="chip-subvalue">{activityCode}</span>
      </div>
      <div className={`auth-car-image-host${isAnimating ? "" : " is-paused"}`}>
        <div className="auth-car-aura auth-car-aura-left"></div>
        <div className="auth-car-aura auth-car-aura-right"></div>
        <div className="auth-car-stage">
          <img
            alt="Контур автомобиля"
            className="auth-car-preview-image"
            src={carPreviewImage}
          />
          {surfaceLayers.map((surface, index) => (
            <span
              aria-hidden="true"
              className={`auth-car-surface-layer${
                index === activeSurfaceIndex ? " is-active" : ""
              }${index === activeSurfaceIndex && !surfaceVisible ? " is-fading" : ""}`}
              key={surface.url}
            >
              <img alt="" className="auth-car-surface-core" src={surface.url} />
              <img alt="" className="auth-car-surface-outline" src={surface.url} />
              <span className="auth-car-surface-fill" style={{ "--surface-url": `url(${surface.url})` }} />
            </span>
          ))}
        </div>
      </div>
    </div>
  );
}
