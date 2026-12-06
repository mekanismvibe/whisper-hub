/* Whisper Hub live capture: microphone samples → 16-bit PCM frames of ~100 ms.
   Runs on the audio thread; the main thread forwards each frame over the WebSocket. */
class PcmCapture extends AudioWorkletProcessor {
  constructor() {
    super();
    this.size = Math.max(160, Math.round(sampleRate / 10));
    this.buffer = new Int16Array(this.size);
    this.filled = 0;
  }

  process(inputs) {
    const channel = inputs[0] && inputs[0][0];
    if (channel) {
      for (let i = 0; i < channel.length; i += 1) {
        const sample = Math.max(-1, Math.min(1, channel[i]));
        this.buffer[this.filled] = sample < 0 ? sample * 0x8000 : sample * 0x7fff;
        this.filled += 1;
        if (this.filled === this.size) {
          this.port.postMessage(this.buffer.buffer, [this.buffer.buffer]);
          this.buffer = new Int16Array(this.size);
          this.filled = 0;
        }
      }
    }
    return true;
  }
}

registerProcessor("pcm-capture", PcmCapture);
