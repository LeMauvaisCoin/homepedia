function copyDuringGesture(url: string) {
  let written = false;

  function write(event: ClipboardEvent) {
    if (!event.clipboardData) return;
    event.clipboardData.setData("text/plain", url);
    event.preventDefault();
    written = true;
  }

  document.addEventListener("copy", write, { once: true });

  try {
    return document.execCommand("copy") && written;
  } catch {
    return false;
  } finally {
    document.removeEventListener("copy", write);
  }
}

export async function copyLink(url: string) {
  if (!navigator.clipboard?.writeText) return copyDuringGesture(url);

  try {
    await navigator.clipboard.writeText(url);

    return true;
  } catch {
    return false;
  }
}
