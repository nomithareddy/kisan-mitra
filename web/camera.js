export class PhotoCamera {
  #session = null;

  async open(video) {
    this.close();
    const session = {video, stream: null};
    this.#session = session;
    try {
      const stream = await navigator.mediaDevices.getUserMedia({
        audio: false,
        video: {facingMode: {ideal: "environment"}, width: {ideal: 1280}, height: {ideal: 960}},
      });
      if (this.#session !== session) {
        stream.getTracks().forEach(track => track.stop());
        return false;
      }
      session.stream = stream;
      video.srcObject = stream;
      await video.play();
      return this.#session === session;
    } catch (error) {
      if (this.#session !== session) return false;
      this.close();
      throw error;
    }
  }

  async capture() {
    const session = this.#session;
    if (!session?.stream?.getVideoTracks().some(track => track.readyState === "live")) return null;
    const {video} = session;
    if (!video.videoWidth || !video.videoHeight) return null;
    const scale = Math.min(1, 1600 / Math.max(video.videoWidth, video.videoHeight));
    const canvas = document.createElement("canvas");
    canvas.width = Math.round(video.videoWidth * scale);
    canvas.height = Math.round(video.videoHeight * scale);
    canvas.getContext("2d").drawImage(video, 0, 0, canvas.width, canvas.height);
    const photo = await new Promise(resolve => canvas.toBlob(resolve, "image/jpeg", 0.88));
    if (this.#session !== session || !photo) return null;
    return new File([photo], "crop-photo.jpg", {type: photo.type});
  }

  close() {
    const session = this.#session;
    this.#session = null;
    if (!session?.stream) return;
    session.stream.getTracks().forEach(track => track.stop());
    session.video.srcObject = null;
  }
}
