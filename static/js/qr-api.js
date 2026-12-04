// API call and response handling for QR generation.
(function () {
  const app = window.QRApp || (window.QRApp = {});

  const backendErrorKeys = {
    "QR color and background color need more contrast.": "backend.lowContrast",
    "Selected QR code quality is not supported.": "backend.invalidQuality",
    "Selected QR code type is not supported.": "backend.invalidType",
    "Selected error correction level is not supported.": "backend.invalidErrorCorrection",
    "Please enter a text or a link before generating a QR code.": "backend.emptyText",
    "Please enter a contact first name and last name.": "validation.contact",
    "Please enter a valid phone number.": "validation.phone",
    "Content is too long for the selected QR code settings.": "backend.capacity",
    "Logo dimensions must fit within 4096 pixels per side and 8 megapixels.": "backend.logoDimensions",
    "Logo must be a valid PNG, JPEG, or WebP image.": "backend.logoFormat",
  };

  function fallbackName(rawName, extension = "png") {
    const value = (rawName || "").trim();
    if (!value) {
      return `qr-code.${extension}`;
    }

    return value.toLowerCase().endsWith(`.${extension}`) ? value : `${value}.${extension}`;
  }

  function extractFilename(contentDisposition) {
    if (!contentDisposition) {
      return null;
    }

    const utf8Match = contentDisposition.match(/filename\*=UTF-8''([^;]+)/i);
    if (utf8Match) {
      return decodeURIComponent(utf8Match[1]);
    }

    const simpleMatch = contentDisposition.match(/filename="?([^";]+)"?/i);
    return simpleMatch ? simpleMatch[1] : null;
  }

  function createQrApi({ elements }) {
    async function generateQrCode(signal) {
      const formData = new FormData(elements.form);
      if (!elements.logoField.files.length) {
        formData.delete("logo");
      }

      let response;
      try {
        response = await fetch(elements.form.action, {
          method: elements.form.method,
          body: formData,
          signal,
        });
      } catch (error) {
        if (error instanceof TypeError) {
          throw new Error("errors.generationFailed", { cause: error });
        }
        throw error;
      }

      if (!response.ok) {
        if (response.status === 413) {
          throw new Error("backend.requestSize");
        }
        if (response.status === 503) {
          throw new Error("backend.busy");
        }
        const errorPayload = await response.json().catch(() => null);
        const errorMessage = errorPayload?.error || "errors.generationFailed";
        throw new Error(backendErrorKeys[errorMessage] || errorMessage);
      }

      const blob = await response.blob();
      const contentDisposition = response.headers.get("Content-Disposition");
      const extension = blob.type === "image/svg+xml" ? "svg" : "png";
      const downloadName = extractFilename(contentDisposition) || fallbackName(formData.get("filename"), extension);

      return { blob, downloadName };
    }

    return {
      generateQrCode,
    };
  }

  app.createQrApi = createQrApi;
}());
