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
    "Please enter a valid email address.": "validation.invalidEmail",
    "Content is too long for the selected QR code settings.": "backend.capacity",
    "Logo dimensions must fit within 4096 pixels per side and 8 megapixels.": "backend.logoDimensions",
    "Logo must be a valid PNG, JPEG, or WebP image.": "backend.logoFormat",
    "Choose a TTF or OTF font for the frame.": "validation.frameFontRequired",
    "Frame font must be 768 KiB or smaller.": "validation.frameFontSize",
    "Frame font must be a valid TTF or OTF file.": "backend.frameFontFormat",
    "The selected font cannot draw some characters in the frame text.": "backend.frameFontGlyphs",
    "The selected font is too complex for the frame text.": "backend.frameFontComplexity",
    "Frame text must be 64 characters or fewer.": "backend.frameTextLength",
    "Selected QR frame is not supported.": "backend.invalidFrame",
    "Selected frame font is not supported.": "backend.invalidFrameFont",
    "Frame color must be a hexadecimal color.": "backend.invalidFrameColor",
  };

  function createQrApi({ elements }) {
    async function generateQrCode(signal, logoFile) {
      const formData = new FormData(elements.form);
      if (formData.get("frame_font") !== "custom" || !formData.get("frame_text")?.trim()) {
        formData.delete("frame_font_file");
      }
      if (logoFile) {
        formData.set("logo", logoFile);
      } else {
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

      return response.blob();
    }

    return {
      generateQrCode,
    };
  }

  app.createQrApi = createQrApi;
}());
