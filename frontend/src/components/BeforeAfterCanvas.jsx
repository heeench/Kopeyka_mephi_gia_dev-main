import { useEffect, useRef, useState } from "react";

function loadImage(url) {
  return new Promise((resolve, reject) => {
    const image = new Image();
    if (/^https?:\/\//i.test(url)) {
      image.crossOrigin = "anonymous";
    }
    image.onload = () => resolve(image);
    image.onerror = reject;
    image.src = url;
  });
}

function drawContainImage(context, image, canvasWidth, canvasHeight) {
  const imageRatio = image.width / image.height;
  const canvasRatio = canvasWidth / canvasHeight;

  let drawWidth = canvasWidth;
  let drawHeight = canvasHeight;

  if (imageRatio > canvasRatio) {
    drawHeight = canvasWidth / imageRatio;
  } else {
    drawWidth = canvasHeight * imageRatio;
  }

  const offsetX = (canvasWidth - drawWidth) / 2;
  const offsetY = (canvasHeight - drawHeight) / 2;

  context.drawImage(image, offsetX, offsetY, drawWidth, drawHeight);
}

export default function BeforeAfterCanvas({
  beforeUrl,
  afterUrl,
  position,
  onPositionChange,
}) {
  const canvasRef = useRef(null);
  const wrapRef = useRef(null);
  const beforeImageRef = useRef(null);
  const afterImageRef = useRef(null);
  const [dragging, setDragging] = useState(false);
  const [ready, setReady] = useState(false);

  useEffect(() => {
    let cancelled = false;

    async function loadImages() {
      if (!beforeUrl || !afterUrl) {
        beforeImageRef.current = null;
        afterImageRef.current = null;
        setReady(false);
        return;
      }

      try {
        setReady(false);
        beforeImageRef.current = null;
        afterImageRef.current = null;

        const [beforeImage, afterImage] = await Promise.all([
          loadImage(beforeUrl),
          loadImage(afterUrl),
        ]);

        if (cancelled) {
          return;
        }

        beforeImageRef.current = beforeImage;
        afterImageRef.current = afterImage;
        setReady(true);
      } catch {
        if (!cancelled) {
          setReady(false);
        }
      }
    }

    loadImages();

    return () => {
      cancelled = true;
    };
  }, [beforeUrl, afterUrl]);

  useEffect(() => {
    if (!ready || !canvasRef.current || !wrapRef.current) {
      return undefined;
    }

    const canvas = canvasRef.current;
    const wrapper = wrapRef.current;
    const context = canvas.getContext("2d");

    function draw() {
      const beforeImage = beforeImageRef.current;
      const afterImage = afterImageRef.current;

      if (!beforeImage || !afterImage || !context) {
        return;
      }

      const rect = wrapper.getBoundingClientRect();
      const dpr = window.devicePixelRatio || 1;
      const width = Math.max(1, Math.round(rect.width));
      const height = Math.max(1, Math.round(rect.height));

      canvas.width = Math.round(width * dpr);
      canvas.height = Math.round(height * dpr);
      canvas.style.width = `${width}px`;
      canvas.style.height = `${height}px`;

      context.setTransform(dpr, 0, 0, dpr, 0, 0);
      context.clearRect(0, 0, width, height);
      drawContainImage(context, afterImage, width, height);

      const splitX = Math.round((width * position) / 100);

      context.save();
      context.beginPath();
      context.rect(0, 0, splitX, height);
      context.clip();
      drawContainImage(context, beforeImage, width, height);
      context.restore();

      context.save();
      context.fillStyle = "rgba(232, 240, 248, 0.92)";
      context.shadowColor = "rgba(0, 0, 0, 0.38)";
      context.shadowBlur = 12;
      context.fillRect(splitX - 1, 0, 2, height);
      context.restore();
    }

    draw();

    const resizeObserver = new ResizeObserver(draw);
    resizeObserver.observe(wrapper);

    return () => resizeObserver.disconnect();
  }, [ready, position]);

  function updatePosition(clientX) {
    if (!wrapRef.current) {
      return;
    }

    const rect = wrapRef.current.getBoundingClientRect();
    if (!rect.width) {
      return;
    }

    const next = ((clientX - rect.left) / rect.width) * 100;
    onPositionChange(Math.min(100, Math.max(0, Math.round(next))));
  }

  function handlePointerDown(event) {
    event.currentTarget.setPointerCapture?.(event.pointerId);
    setDragging(true);
    updatePosition(event.clientX);
  }

  function handlePointerMove(event) {
    if (!dragging) {
      return;
    }

    updatePosition(event.clientX);
  }

  function handlePointerUp(event) {
    if (event.currentTarget.hasPointerCapture?.(event.pointerId)) {
      event.currentTarget.releasePointerCapture(event.pointerId);
    }
    setDragging(false);
  }

  function handleKeyDown(event) {
    const step = event.shiftKey ? 10 : 2;

    if (event.key === "ArrowLeft") {
      event.preventDefault();
      onPositionChange(Math.max(0, position - step));
    } else if (event.key === "ArrowRight") {
      event.preventDefault();
      onPositionChange(Math.min(100, position + step));
    } else if (event.key === "Home") {
      event.preventDefault();
      onPositionChange(0);
    } else if (event.key === "End") {
      event.preventDefault();
      onPositionChange(100);
    }
  }

  return (
    <div
      aria-label="Сравнение до и после"
      aria-valuemax={100}
      aria-valuemin={0}
      aria-valuenow={position}
      aria-valuetext={`${position}% исходника`}
      className={`before-after-canvas-shell ${dragging ? "dragging" : ""}`}
      onKeyDown={handleKeyDown}
      onPointerDown={handlePointerDown}
      onPointerLeave={handlePointerUp}
      onPointerMove={handlePointerMove}
      onPointerUp={handlePointerUp}
      ref={wrapRef}
      role="slider"
      tabIndex={0}
    >
      <canvas className="before-after-canvas" ref={canvasRef}></canvas>

      {!ready && (
        <div className="before-after-placeholder">
          <strong>Подготавливаем сравнение</strong>
          <span>Загружаем исходник и результат</span>
        </div>
      )}

      <span className="before-after-label before">До</span>
      <span className="before-after-label after">После</span>

      <span
        aria-hidden="true"
        className="before-after-handle"
        style={{ left: `${position}%` }}
      >
        <span></span>
      </span>
    </div>
  );
}
