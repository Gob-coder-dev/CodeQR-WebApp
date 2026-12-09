// QR preview state, download, and clipboard copy.
(function () {
  const app = window.QRApp || (window.QRApp = {});

  function isSvg(mimeType) {
    return mimeType.split(";", 1)[0].trim().toLowerCase() === "image/svg+xml";
  }

  function downloadName(value, mimeType) {
    const extension = isSvg(mimeType) ? "svg" : "png";
    const sanitized = value.trim()
      .replace(/\.(png|svg)$/i, "")
      .replace(/[<>:"/\\|?*\x00-\x1F\s]+/g, "-")
      .replace(/-{2,}/g, "-")
      .replace(/^[ ._-]+|[ ._-]+$/g, "");
    return `${sanitized || "qr-code"}.${extension}`;
  }

  function createPreview({ elements, setStatus }) {
    let currentPreview = null;

    function triggerDownload(blob, filename) {
      const url = window.URL.createObjectURL(blob);
      const anchor = document.createElement("a");

      anchor.href = url;
      anchor.download = filename;
      document.body.appendChild(anchor);
      anchor.click();
      anchor.remove();

      window.setTimeout(() => window.URL.revokeObjectURL(url), 0);
    }

    function markOutdated() {
      if (!currentPreview) {
        return;
      }
      currentPreview.outdated = true;
      elements.previewOutdated.hidden = false;
      elements.downloadButton.disabled = true;
      elements.copyButton.disabled = true;
    }

    async function setCurrentPreview(blob, signal, transparent, animatePreview) {
      const url = window.URL.createObjectURL(blob);
      try {
        await loadImage(url);
        if (signal.aborted) {
          return false;
        }

        const previous = currentPreview;
        currentPreview = { blob, url, outdated: false };
        elements.previewImage.src = url;
        elements.preview.hidden = false;
        elements.previewFrame.toggleAttribute("data-transparent", transparent);
        elements.previewOutdated.hidden = true;
        elements.downloadButton.disabled = false;
        elements.copyButton.disabled = false;
        if (animatePreview && matchMedia("(prefers-reduced-motion: no-preference)").matches) {
          elements.previewImage.animate([{ opacity: 0.8 }, { opacity: 1 }], {
            duration: 150,
            easing: getComputedStyle(elements.previewImage).getPropertyValue("--press-ease").trim(),
          });
        }
        if (previous) {
          window.URL.revokeObjectURL(previous.url);
        }
        return true;
      } finally {
        if (currentPreview?.url !== url) {
          window.URL.revokeObjectURL(url);
        }
      }
    }

    async function loadImage(url) {
      const image = new Image();
      image.src = url;
      try {
        await image.decode();
      } catch (error) {
        throw new Error("errors.imagePrepare", { cause: error });
      }
      return image;
    }

    async function convertSvgBlobToPng(svgBlob) {
      const url = window.URL.createObjectURL(svgBlob);
      try {
        const image = await loadImage(url);
        const canvas = document.createElement("canvas");
        canvas.width = image.naturalWidth;
        canvas.height = image.naturalHeight;
        const context = canvas.getContext("2d");
        context.drawImage(image, 0, 0);

        return await new Promise((resolve, reject) => {
          canvas.toBlob((blob) => {
            if (blob) {
              resolve(blob);
            } else {
              reject(new Error("errors.svgCopyFailed"));
            }
          }, "image/png");
        });
      } finally {
        window.URL.revokeObjectURL(url);
      }
    }

    function downloadCurrentPreview() {
      if (currentPreview && !currentPreview.outdated) {
        const { blob } = currentPreview;
        triggerDownload(blob, downloadName(elements.filenameField.value, blob.type));
      }
    }

    async function copyCurrentPreview() {
      const preview = currentPreview;
      if (!preview || preview.outdated) {
        return;
      }

      if (!navigator.clipboard?.write || !window.ClipboardItem) {
        setStatus("errors.copyUnavailable", "error");
        return;
      }

      try {
        const blob =
          isSvg(preview.blob.type)
            ? await convertSvgBlobToPng(preview.blob)
            : preview.blob;

        if (currentPreview !== preview || preview.outdated) {
          return;
        }

        await navigator.clipboard.write([
          new ClipboardItem({
            "image/png": blob,
          }),
        ]);
        if (currentPreview === preview && !preview.outdated) {
          setStatus("status.copied", "success");
        }
      } catch (error) {
        if (currentPreview === preview && !preview.outdated) {
          setStatus(error.message || "errors.copyFailed", "error");
        }
      }
    }

    return {
      copyCurrentPreview,
      downloadCurrentPreview,
      markOutdated,
      setCurrentPreview,
    };
  }

  app.createPreview = createPreview;
}());
