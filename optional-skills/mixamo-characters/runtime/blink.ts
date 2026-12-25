const EVERY = [2, 6] as const;
const SECONDS = 0.16;

const wait = (): number => EVERY[0] + Math.random() * (EVERY[1] - EVERY[0]);

/** Decides when the eyes close. */
export class Blink {
  private next = wait();

  /** How far the eyes are closed, from 0 to 1. */
  update(seconds: number): number {
    this.next -= seconds;
    if (this.next < -SECONDS) {
      this.next = wait();
    }
    const into = -this.next / SECONDS;
    if (into <= 0) {
      return 0;
    }
    return into < 0.25 || into > 0.8 ? 0.5 : 1;
  }
}
