// Location picker for the "Report a problem" form.
// The map opens on the whole of Nepal. The citizen clicks the map (or uses GPS); the pin's position fills the
// latitude/longitude inputs. A click while zoomed out also zooms in, so the pin can be dragged to the exact spot.
(async function () {
  const picker = document.querySelector("[data-location-picker]");
  if (!picker || !window.NVMap) return;

  const latInput = picker.querySelector('input[name="latitude"]');
  const lngInput = picker.querySelector('input[name="longitude"]');
  const gpsButton = picker.querySelector("[data-use-gps]");
  const gpsStatus = picker.querySelector("[data-gps-status]");

  const map = await NVMap.create(picker.querySelector("[data-map]"), { center: [28.3949, 84.124], zoom: 7 });
  map.nepal();
  let marker = null;

  function setPoint(lat, lng, { pan = true } = {}) {
    if (marker) {
      marker.move(lat, lng);
    } else {
      marker = map.pin(lat, lng, { draggable: true, title: "Problem location", onDrag: fillInputs });
    }
    if (pan) map.view(lat, lng, Math.max(map.zoom(), 16));
  }

  function fillInputs(lat, lng) {
    // The server accepts at most 6 decimal places (about 10 cm).
    latInput.value = Number(lat).toFixed(6);
    lngInput.value = Number(lng).toFixed(6);
  }

  map.onClick((lat, lng) => {
    setPoint(lat, lng, { pan: map.zoom() < 15 });
    fillInputs(lat, lng);
    gpsStatus.textContent = picker.dataset.labelPicked || "";
  });

  function inputsChanged() {
    const lat = parseFloat(latInput.value);
    const lng = parseFloat(lngInput.value);
    if (Number.isFinite(lat) && Number.isFinite(lng) && Math.abs(lat) <= 90 && Math.abs(lng) <= 180) {
      setPoint(lat, lng);
    }
  }
  inputsChanged(); // show the pin again if the form was re-displayed with errors

  gpsButton.addEventListener("click", () => {
    if (!("geolocation" in navigator)) {
      gpsStatus.textContent = "Your browser does not support location. Please click the map instead.";
      return;
    }
    gpsStatus.textContent = "Finding your location…";
    gpsButton.disabled = true;
    navigator.geolocation.getCurrentPosition(
      (position) => {
        const { latitude, longitude, accuracy } = position.coords;
        setPoint(latitude, longitude);
        fillInputs(latitude, longitude);
        gpsStatus.textContent = `Location found (accurate to about ${Math.round(accuracy)} m). Drag the pin if needed.`;
        gpsButton.disabled = false;
      },
      (error) => {
        gpsStatus.textContent =
          error.code === error.PERMISSION_DENIED
            ? "Location permission was denied. Please click the map instead."
            : "Could not get your location. Please click the map instead.";
        gpsButton.disabled = false;
      },
      { enableHighAccuracy: true, timeout: 15000, maximumAge: 0 }
    );
  });
})();
