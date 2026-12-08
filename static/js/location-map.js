// The pin and the location fields share the coordinates sent to the QR generator.
(function () {
  const app = window.QRApp || (window.QRApp = {});
  const defaultCenter = [46.6, 2.4];
  const osmAttribution = '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>';

  function coordinate(value, limit) {
    const text = value.trim().replace(",", ".");
    const number = Number(text);
    return text.length <= 32 && /^[+-]?(?:\d+(?:\.\d+)?|\.\d+)$/.test(text) &&
      Math.abs(number) <= limit ? number : null;
  }

  function loadAsset(element, url) {
    return new Promise((resolve, reject) => {
      element.addEventListener("load", resolve, { once: true });
      element.addEventListener("error", reject, { once: true });
      if (element instanceof HTMLLinkElement) {
        element.rel = "stylesheet";
        element.href = url;
      } else {
        element.src = url;
      }
      document.head.append(element);
    });
  }

  function createLocationMap({ translate }) {
    const fields = document.querySelector("#qr-fields-location");
    const picker = fields.querySelector("#location-map-picker");
    const surface = picker.querySelector("#location-map");
    const mapStatus = picker.querySelector("#location-map-status");
    const summary = picker.querySelector("#location-map-selection");
    const chooseCenter = picker.querySelector("#location-map-center");
    const latitude = document.querySelector("#location-latitude");
    const longitude = document.querySelector("#location-longitude");
    let leafletReady = null;
    let map;
    let marker;
    let mapStatusKey = "";
    let updateTimer;
    let updatingFromMap = false;

    function loadLeaflet() {
      if (!leafletReady) {
        const styles = document.createElement("link");
        const script = document.createElement("script");
        leafletReady = Promise.all([
          loadAsset(styles, picker.dataset.mapStyles),
          loadAsset(script, picker.dataset.mapScript),
        ]).catch((error) => {
          styles.remove();
          script.remove();
          leafletReady = null;
          throw error;
        });
      }
      return leafletReady;
    }

    function readCoordinates() {
      const lat = coordinate(latitude.value, 90);
      const lng = coordinate(longitude.value, 180);
      return lat !== null && lng !== null ? [lat, lng] : null;
    }

    function showSelection(point) {
      summary.textContent = point
        ? translate("map.selected", { lat: point[0], lng: point[1] })
        : "";
      if (!map || !point) {
        marker?.remove();
        return;
      }
      marker.setLatLng(point).addTo(map);
    }

    function setMapStatus(key = "") {
      mapStatusKey = key;
      mapStatus.textContent = key ? translate(key) : "";
    }

    function updateText() {
      setMapStatus(mapStatusKey);
      locationSearch.updateText();
      if (map) {
        for (const [direction, key] of [["in", "map.zoomIn"], ["out", "map.zoomOut"]]) {
          const button = surface.querySelector(".leaflet-control-zoom-" + direction);
          button.title = translate(key);
          button.setAttribute("aria-label", button.title);
        }
        marker.options.alt = translate("map.marker");
        const icon = marker.getElement();
        if (icon) {
          icon.alt = marker.options.alt;
        }
      }
      showSelection(readCoordinates());
    }

    function select(lat, lng) {
      clearTimeout(updateTimer);
      const point = [lat, lng].map((number) => Number(number.toFixed(6)));
      showSelection(point);
      const values = point.map(String);
      if (latitude.value === values[0] && longitude.value === values[1]) {
        return point;
      }
      [latitude.value, longitude.value] = values;
      updatingFromMap = true;
      for (const field of [latitude, longitude]) {
        field.dispatchEvent(new Event("input", { bubbles: true }));
      }
      updatingFromMap = false;
      return point;
    }

    function followFields() {
      if (updatingFromMap) {
        return;
      }
      clearTimeout(updateTimer);
      updateTimer = setTimeout(() => {
        const point = readCoordinates();
        if (map && point) {
          map.setView(point, Math.max(map.getZoom(), 16), { animate: false });
        }
        showSelection(point);
      }, 240);
    }

    function selectMapPoint(latlng) {
      const { lat, lng } = map.wrapLatLng(latlng);
      select(lat, lng);
    }

    function initializeMap() {
      const leaflet = window.L;
      map = leaflet.map(surface, { worldCopyJump: true, zoomControl: false, scrollWheelZoom: false });
      leaflet.control.zoom({
        zoomInTitle: translate("map.zoomIn"), zoomOutTitle: translate("map.zoomOut"),
      }).addTo(map);
      map.attributionControl.setPrefix(false);
      marker = leaflet.marker(defaultCenter, { draggable: true, alt: translate("map.marker") });
      marker.on("dragend", () => selectMapPoint(marker.getLatLng()));
      map.on("click", ({ latlng }) => selectMapPoint(latlng));
      const tiles = leaflet.tileLayer(picker.dataset.tileUrl, { attribution: osmAttribution, maxZoom: 19 });
      let tileLoaded = false;
      tiles.on("loading", () => { tileLoaded = false; });
      tiles.on("tileload", () => { tileLoaded = true; });
      tiles.on("load", () => setMapStatus(tileLoaded ? "" : "map.tileError"));
      tiles.addTo(map);
    }

    async function updateVisibility() {
      if (fields.hidden) {
        locationSearch.close();
        clearTimeout(updateTimer);
        map?.remove();
        map = marker = null;
        chooseCenter.disabled = true;
        return;
      }
      if (map) {
        return;
      }
      setMapStatus("map.loading");
      showSelection(readCoordinates());
      try {
        await loadLeaflet();
        if (fields.hidden || map) {
          return;
        }
        initializeMap();
        const point = readCoordinates();
        map.setView(point ?? defaultCenter, point ? 16 : 6);
        showSelection(point);
        chooseCenter.disabled = false;
        setMapStatus();
      } catch {
        setMapStatus("map.tileError");
      }
    }

    const locationSearch = createLocationSearch({
      picker, translate, coordinateField: latitude,
      onSelect(lat, lng) {
        const point = select(lat, lng);
        map?.setView(point, 17);
      },
    });
    picker.hidden = false;
    chooseCenter.addEventListener("click", () => selectMapPoint(map.getCenter()));
    latitude.addEventListener("input", followFields);
    longitude.addEventListener("input", followFields);

    return { updateVisibility, updateText };
  }

  function streetNumber(value) {
    const match = value.match(/^(\d+)(?:\s*(bis|ter|quater|[a-z]))?(?=\s|$)/i);
    return match ? match[1] + (match[2] ?? "").toLowerCase() : "";
  }

  function frenchResults(data, query) {
    const number = streetNumber(query);
    const matches = data.results ?? [];
    const exactNumber = (item) => item.kind === "housenumber" && streetNumber(item.fulltext ?? "") === number;
    const ordered = number
      ? [...matches.filter(exactNumber), ...matches.filter((item) => !exactNumber(item))]
      : matches;
    return ordered.map(({ y, x, fulltext, kind }) => ({ lat: y, lng: x, label: fulltext, kind }));
  }

  function worldResults(data) {
    return (data.features ?? []).filter(({ geometry }) => geometry?.type === "Point").map((feature) => {
      const [lng, lat] = feature.geometry.coordinates;
      const { name, street, housenumber, postcode, city, district, state, country, osm_key, type } =
        feature.properties ?? {};
      const address = [housenumber, street].filter(Boolean).join(" ");
      const locality = [postcode, city || district].filter(Boolean).join(" ");
      const label = [...new Set([address, name, locality, state, country].filter(Boolean))].join(", ");
      return { lat, lng, label, kind: type === "street" || osm_key === "highway" ? "street" : type };
    });
  }

  function createLocationSearch({ picker, translate, coordinateField, onSelect }) {
    const wrapper = picker.querySelector(".location-search-form");
    const popup = wrapper.querySelector(".location-search-popup");
    const input = wrapper.querySelector("#location-search");
    const status = popup.querySelector("#location-search-status");
    const results = popup.querySelector("#location-search-results");
    const form = document.querySelector("#location-search-form");
    let timer;
    let request;
    let active = -1;
    let options = [];
    let statusKey = "";

    function cancel() {
      clearTimeout(timer);
      timer = null;
      request?.abort();
      request = null;
    }

    function show(items, message = "", offerWorld = false) {
      options = offerWorld ? [...items, { action: "world", labelKey: "map.worldSearch" }] : items;
      statusKey = message;
      active = -1;
      input.removeAttribute("aria-activedescendant");
      results.replaceChildren(...options.map((option, index) => {
        const row = document.createElement("li");
        row.id = results.id + "-" + index;
        row.dataset.index = index;
        row.setAttribute("role", "option");
        row.setAttribute("aria-selected", "false");
        row.textContent = option.labelKey ? translate(option.labelKey) : option.label;
        if (option.kind === "street") {
          const detail = document.createElement("small");
          detail.textContent = translate("map.streetOnly");
          row.append(detail);
        }
        if (option.action) {
          row.className = "location-search-action";
        }
        return row;
      }));
      results.hidden = !options.length;
      popup.hidden = results.hidden && !message;
      status.textContent = message ? translate(message) : "";
      input.setAttribute("aria-expanded", String(!results.hidden));
    }

    function updateText() {
      status.textContent = statusKey ? translate(statusKey) : "";
      for (const [index, row] of Array.from(results.children).entries()) {
        const option = options[index];
        if (option.labelKey) {
          row.textContent = translate(option.labelKey);
        } else if (option.kind === "street") {
          row.querySelector("small").textContent = translate("map.streetOnly");
        }
      }
    }

    function close() {
      cancel();
      show([]);
    }

    async function find(world = false) {
      cancel();
      const query = input.value.trim();
      if (query.length < 3) {
        show([], "map.queryShort");
        return;
      }

      const controller = new AbortController();
      request = controller;
      const timeout = setTimeout(() => controller.abort(), 8000);
      show([], "map.searching");
      const url = new URL(world ? picker.dataset.searchUrl : picker.dataset.addressUrl);
      if (world) {
        url.searchParams.set("q", query);
        url.searchParams.set("limit", "5");
        const language = document.documentElement.lang;
        if (language === "en" || language === "fr") {
          url.searchParams.set("lang", language);
        }
      } else {
        url.searchParams.set("text", query);
        url.searchParams.set("type", "StreetAddress,PositionOfInterest");
        url.searchParams.set("maximumResponses", "5");
      }

      try {
        const response = await fetch(url, { signal: controller.signal });
        if (!response.ok) {
          throw new Error("Place search failed");
        }
        const data = await response.json();
        if (request === controller) {
          const items = (world ? worldResults(data) : frenchResults(data, query)).filter(({ lat, lng, label }) =>
            Number.isFinite(lat) && Number.isFinite(lng) && Math.abs(lat) <= 90 && Math.abs(lng) <= 180 && label);
          show(items, items.length ? "" : (world ? "map.noResults" : "map.noLocalResults"), !world);
        }
      } catch {
        if (request === controller) {
          show([
            { action: "retry", world, labelKey: "map.retrySearch" },
            { action: "manual", labelKey: "map.enterCoordinates" },
          ], controller.signal.aborted ? "map.searchTimeout" : "map.searchError", !world);
        }
      } finally {
        clearTimeout(timeout);
        if (request === controller) {
          request = null;
        }
      }
    }

    function schedule() {
      close();
      if (input.value.trim().length >= 3) {
        timer = setTimeout(find, 320);
      }
    }

    function choose(index) {
      const option = options[index];
      if (!option) {
        return;
      }
      if (option.action === "world") {
        find(true);
        return;
      }
      if (option.action === "retry") {
        find(option.world);
        return;
      }
      if (option.action === "manual") {
        close();
        coordinateField.focus();
        return;
      }
      input.value = option.label;
      close();
      onSelect(option.lat, option.lng);
    }

    input.addEventListener("input", (event) => {
      if (!event.isComposing) {
        schedule();
      } else {
        close();
      }
    });
    input.addEventListener("compositionend", schedule);
    form.addEventListener("submit", (event) => {
      event.preventDefault();
      if (active >= 0) {
        choose(active);
      } else if (options.length) {
        choose(0);
      } else if (!request) {
        find();
      }
    });

    input.addEventListener("keydown", (event) => {
      if (event.isComposing) {
        return;
      }
      if (event.key === "Escape" && (!popup.hidden || timer)) {
        event.preventDefault();
        close();
      } else if (event.key === "Tab") {
        close();
      } else if (event.key === "ArrowDown" || event.key === "ArrowUp") {
        if (!options.length) {
          if (!request && !timer) {
            schedule();
          }
          return;
        }
        event.preventDefault();
        const step = event.key === "ArrowDown" ? 1 : -1;
        active = active < 0 && step < 0 ? options.length - 1
          : Math.max(0, Math.min(options.length - 1, active + step));
        for (const [index, row] of Array.from(results.children).entries()) {
          row.setAttribute("aria-selected", String(index === active));
        }
        const row = results.children[active];
        input.setAttribute("aria-activedescendant", row.id);
        const bottom = row.offsetTop + row.offsetHeight;
        if (row.offsetTop < popup.scrollTop) {
          popup.scrollTop = row.offsetTop;
        } else if (bottom > popup.scrollTop + popup.clientHeight) {
          popup.scrollTop = bottom - popup.clientHeight;
        }
      }
    });
    results.addEventListener("mousedown", (event) => event.preventDefault());
    results.addEventListener("click", (event) => {
      const row = event.target.closest("[data-index]");
      if (row) {
        choose(Number(row.dataset.index));
      }
    });
    document.addEventListener("pointerdown", (event) => {
      if (!wrapper.contains(event.target) && (!popup.hidden || timer || request)) {
        close();
      }
    });
    return { close, updateText };
  }

  app.createLocationMap = createLocationMap;
  app.parseCoordinate = coordinate;
}());
