const slides = Array.from(document.querySelectorAll(".slide"));

const previous = document.querySelector("#previous");

const next = document.querySelector("#next");

const position = document.querySelector("#position");

const fullscreen = document.querySelector("#fullscreen");

let current = 0;

function showSlide(index = 0) {
  current = Math.max(0, Math.min(index, slides.length - 1));

  for (const [slideIndex, slide] of slides.entries()) {
    slide.hidden = slideIndex !== current;
  }

  previous.disabled = current === 0;
  next.disabled = current === slides.length - 1;
  position.textContent = `${current + 1} / ${slides.length}`;
}

previous.addEventListener("click", () => showSlide(current - 1));

next.addEventListener("click", () => showSlide(current + 1));

fullscreen.hidden = !document.fullscreenEnabled;

fullscreen.addEventListener("click", () => {
  const change = document.fullscreenElement
    ? document.exitFullscreen()
    : document.documentElement.requestFullscreen();

  change.catch(() => {
    fullscreen.textContent = "Plein écran indisponible";
    fullscreen.disabled = true;
  });
});

document.addEventListener("fullscreenchange", () => {
  fullscreen.textContent = document.fullscreenElement
    ? "Quitter le plein écran"
    : "Plein écran";
});

document.addEventListener("keydown", (event) => {
  const destinations = new Map([
    ["ArrowLeft", current - 1],
    ["PageUp", current - 1],
    ["ArrowRight", current + 1],
    ["PageDown", current + 1],
    ["Home", 0],
    ["End", slides.length - 1],
  ]);

  const destination = destinations.get(event.key);

  if (destination === undefined) return;

  event.preventDefault();
  showSlide(destination);
});

showSlide(0);
