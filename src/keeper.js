// The Keeper: the dead lighthouse keeper who watches every run over a crackling radio and roasts the living.
// Plays in solo and co-op. Lines are subtitles spoken in a synthesized radio grumble (audio.js 'kp*' syllables),
// so there is no recorded voice to license. Settings > Keeper roasts turns him off.
const LINES = {
  down: [
    'Down already? The tide is not even in.',
    'On your back again. The gulls are taking notes.',
    'That is not a nap. That is a rehearsal for your funeral.',
    'I have seen driftwood put up more of a fight.',
    'Flat on the boards. Very dignified.',
  ],
  secondwind: [
    'Second Wind. Breathe, or do not. Your choice.',
    'Gasping on the floor. Get up before they notice.',
  ],
  teamdown: [
    '{name} is down. Somebody slap some sense into them.',
    '{name} found the floor. Go and fetch them.',
    'Man down. It is {name}. Of course it is.',
    '{name} is taking a lie-down. Wake them the hard way.',
    'Listen. That gurgling is {name}. Hurry.',
  ],
  revived: [
    '{name} slapped you back to life. Say thank you.',
    'Back up. Your cheek will remember that one.',
    'That slap was mercy. Do not waste it.',
    'Awake again. {name} hits harder than the Drowned.',
  ],
  reviver: [
    'A fine slap. They will feel it next week.',
    'Nothing fixes dying like an open hand.',
    'Good hand. Do not get used to it.',
  ],
  bleedout: [
    '{name} bled out. The sea keeps what it takes.',
    'Too slow. {name} is fish food until the next round.',
    'There goes {name}. I will save them a seat.',
  ],
  selfbleed: [
    'You bled out. Sit and watch them do it properly.',
    'Gone until the next round. Think about what you did.',
    'Nobody came. Story of your life.',
  ],
  back: [
    'Back from the dead. Try to stay that way.',
    'The tide spat you out. Lucky you.',
  ],
  gameover: [
    'And the light goes out. Again.',
    'The Drowned thank you for the meal.',
    'Another crew for the bottom of the bay.',
  ],
  selfblast: [
    'Blowing yourself up. Bold. Stupid, but bold.',
    'You know which end of that goes off, yes?',
  ],
  fishget: [
    'A fish. You paid nine hundred and fifty for a fish.',
    'Congratulations. It is a fish. It will not help.',
    'The sea has a sense of humour. Hold him proudly.',
  ],
  fish: [
    'You slapped it with a fish. It did not care.',
    'That fish has done more harm to your dignity than to them.',
    'Stop hitting the dead with seafood.',
    'Steve is doing his best. His best is nothing.',
  ],
  gull: [
    'A gull just mugged you. In front of everyone.',
    'The bird has your bullets. Shoot the bird.',
    'Even the gulls know you are an easy mark.',
  ],
  gullshot: [
    'Feathers everywhere. Justice.',
    'Shot the thief. Count your bullets.',
  ],
  ghostship: [
    'The Mourning Star. She only comes for the ones who last.',
    'My old ship. Do not wave. She waves back.',
    'She went down with all hands. Most of them are still aboard.',
  ],
  round: [
    'Round {round}. Still breathing? Unexpected.',
    'Round {round}. The bay is getting crowded.',
    'Round {round}. I have stopped placing bets against you.',
  ],
};

export class Keeper {
  constructor(game) { this.g = game; this.cool = 0; this.last = {}; this.el = null; this.hideT = 0; this.q = null; }
  get on() { return this.g.settings.keeper !== false; }
  // ctx: string name or { name, round }; prio lines skip the cooldown
  say(kind, ctx, prio = false) {
    if (!this.on) return; const list = LINES[kind]; if (!list) return;
    if (this.cool > 0 && !prio) return;
    let i = Math.floor(Math.random() * list.length); if (list.length > 1 && i === this.last[kind]) i = (i + 1) % list.length; this.last[kind] = i;
    const c = typeof ctx === 'object' && ctx ? ctx : { name: ctx };
    const text = list[i].replace('{name}', c.name || 'someone').replace('{round}', c.round ?? '');
    this.cool = 9; this._show(text); this._speak(text);
  }
  _show(text) {
    if (!this.el) { this.el = document.createElement('div'); this.el.id = 'keeperline'; document.body.appendChild(this.el); }
    this.el.innerHTML = `<b>THE KEEPER</b>${text.replace(/[<>&]/g, '')}`; this.el.classList.add('show');
    this.hideT = 1.6 + text.length * 0.055;
  }
  // a gravelly radio grumble paced to the line: one syllable per ~2.6 letters, pauses at punctuation
  _speak(text) {
    const a = this.g.audio; if (!a.ctx) return; a.ui('radio_on', 0.55);
    let t = 0.12; const words = text.split(/\s+/);
    for (const w of words) {
      const syl = Math.max(1, Math.round(w.replace(/[^a-z]/gi, '').length / 2.6));
      for (let k = 0; k < syl; k++) { const n = Math.floor(Math.random() * 8); a.play(`kp${n}`, { bus: 'ui', vol: 0.85, rev: 0, max: 3, rate: 0.9 + Math.random() * 0.16, delay: t }); t += 0.1 + Math.random() * 0.05; }
      t += /[.?!]$/.test(w) ? 0.28 : /,$/.test(w) ? 0.16 : 0.05;
    }
    a.play('radio_on', { bus: 'ui', vol: 0.4, rev: 0, max: 3, rate: 1.2, delay: t });
  }
  update(dt) {
    this.cool = Math.max(0, this.cool - dt);
    if (this.hideT > 0) { this.hideT -= dt; if (this.hideT <= 0 && this.el) this.el.classList.remove('show'); }
  }
  clear() { this.hideT = 0; if (this.el) this.el.classList.remove('show'); }
}
