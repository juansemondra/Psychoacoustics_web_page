const played = { ref: false, x: false, y: false };
const audios = [...document.querySelectorAll("audio")];
const gate = document.querySelector("#gate");
const submit = document.querySelector("#submit");

function current() {
  return audios.find((audio) => !audio.paused);
}

function update() {
  const ready = played.ref && played.x && played.y;
  gate.hidden = ready;
}

document.querySelectorAll(".player button").forEach((button) => {
  button.addEventListener("click", () => {
    const role = button.dataset.role;
    const audio = audios.find((item) => item.dataset.role === role);
    const playing = current();
    if (playing && playing !== audio) {
      playing.pause();
      playing.currentTime = 0;
    }
    if (!audio.paused) {
      audio.pause();
      return;
    }
    audio.play();
  });
});

audios.forEach((audio) => {
  audio.addEventListener("play", () => {
    played[audio.dataset.role] = true;
    document.querySelector(`input[name="played_${audio.dataset.role}"]`).value = "1";
    const button = document.querySelector(`.player button[data-role="${audio.dataset.role}"]`);
    button.textContent = "Pause";
    update();
  });
  audio.addEventListener("pause", () => {
    const button = document.querySelector(`.player button[data-role="${audio.dataset.role}"]`);
    button.textContent = "Play";
  });
  audio.addEventListener("ended", () => {
    const button = document.querySelector(`.player button[data-role="${audio.dataset.role}"]`);
    button.textContent = "Play";
  });
});

update();

const nextNode = document.querySelector("#next-media");
const nextUrls = nextNode ? JSON.parse(nextNode.textContent) : [];
let prefetched = false;

function prefetchNext() {
  if (prefetched || !nextUrls.length) return;
  if (!audios.every((audio) => audio.readyState >= HTMLMediaElement.HAVE_ENOUGH_DATA)) return;
  prefetched = true;
  nextUrls.forEach((url) => {
    fetch(url, { cache: "force-cache", credentials: "same-origin" }).catch(() => {});
  });
}

audios.forEach((audio) => audio.addEventListener("canplaythrough", prefetchNext));
prefetchNext();
