/* The Tribunal: the words of the film and their places on the timeline.
   The film is Thomas Cole's three paintings of one city; the words tell the case TRB-JS-001.
   Every sentence about the case rests on the agreed fact named in its label (cases/TRB-JS-001/charge_sheet.json).
   The facts in the overlays are copied word for word; tests/test_film.py checks them against the charge sheet.

   `at(id, sec)` is a moment: `sec` seconds into the part called `id`. The parts are
   hero, in (the flight to the frame), ch1, ch2, ch3, out (back into the hall, now in ruins), finale, return.
   The moments, ranges and widths are the design's own and belong to the engine (js/hero3d.js): change words, not numbers. */
export function buildContent(at, end) {
  const PAINTED = 'The New York Historical, New York';
  const CHAPTERS = [
    {
      start: at('ch1', 0.35), end: at('ch2'),
      cardCaption: 'I, The queen: facts 1 and 8',
      thumb: 'assets/paintings/consummation-thumb.webp',
      overlay: {
        year: 'Chapter one',
        title: 'The queen',
        label: ['Painting: The Consummation of Empire', 'Thomas Cole, 1835–36', PAINTED],
        image: 'assets/paintings/consummation.webp',
        alt: 'The Consummation of Empire by Thomas Cole: a marble city around a harbour at noon.',
        text: [
          'F1. Daenerys had claimed the Iron Throne. She commanded the dragon Drogon, the Unsullied army, and the Dothraki riders.',
          'F8. Earlier, Daenerys had freed enslaved people. She had also fought the Army of the Dead, and she lost much in that war, both personally and militarily.',
        ],
      },
    },
    {
      start: at('ch2'), end: at('ch3'),
      cardCaption: 'II, The burning: facts 2, 3, 4',
      thumb: 'assets/paintings/destruction-thumb.webp',
      overlay: {
        year: 'Chapter two',
        title: 'The burning',
        label: ['Painting: Destruction', 'Thomas Cole, 1836', PAINTED],
        image: 'assets/paintings/destruction.webp',
        alt: 'Destruction by Thomas Cole: the same city burning under a storm.',
        text: [
          'F2. The defenses of King’s Landing had collapsed, and the bells had rung to signal surrender. Daenerys then kept attacking the city with Drogon. She killed huge numbers of soldiers and ordinary people.',
          'F3. Jon saw the city destroyed and its people killed. He also saw Grey Worm, acting on Daenerys’s authority, execute Lannister soldiers who had surrendered.',
          'F4. After the battle, Daenerys gave a public speech. She called the conquest a liberation. She said she planned to free other lands beyond King’s Landing in the same way.',
        ],
      },
    },
    {
      start: at('ch3'), end: at('out'),
      cardCaption: 'III, The killing: facts 5, 6, 7',
      thumb: 'assets/paintings/desolation-thumb.webp',
      overlay: {
        year: 'Chapter three',
        title: 'The killing',
        label: ['Painting: Desolation', 'Thomas Cole, 1836', PAINTED],
        image: 'assets/paintings/desolation.webp',
        alt: 'Desolation by Thomas Cole: overgrown ruins under a rising moon.',
        text: [
          'F5. Tyrion warned Jon that Daenerys was a danger to others, including Jon’s sisters. Jon then asked Daenerys to spare Tyrion and to show mercy to people who opposed her. As Jon understood her answer, she refused.',
          'F6. Jon met Daenerys alone in the throne room. She was not attacking him when he stabbed her. She had no trial and no warning.',
          'F7. Jon loved Daenerys and had sworn loyalty to her. By birth, he also had his own claim to the throne, which competed with hers. He had said many times that he did not want to use it.',
        ],
      },
    },
  ];

  /* Card is hidden while the camera is between paintings. */
  const CARD_RANGES = [
    [at('ch1', 1.3), at('ch1', 11.8)],
    [at('ch2', 1.3), at('ch2', 8.9)],
    [at('ch3', 5.6), at('ch3', 9.6)],
  ];

  /* Rail is visible from the first painting to the way out. */
  const RAIL_RANGE = [at('ch1', 0.35), at('out', 0.4)];

  const SCENES = [
    {
      id: 'hero', type: 'title', ranges: [[0, at('in', 1.6)], [at('return', 4.84), end + 1]],
      label: 'Case TRB-JS-001', title: 'The<br>Tribunal',
      body: 'A queen is dead. The man who loved her killed her. Hear the case, then judge it yourself.', width: 244, phoneWidth: 260,
    },
    {
      id: 'ch1', type: 'title', range: [at('ch1', 1.3), at('ch1', 3.8)],
      label: 'Agreed fact 8', title: 'She had<br>freed people',
      body: 'Daenerys Targaryen freed enslaved people. She fought the Army of the Dead, and lost much in that war.', width: 244, phoneWidth: 308,
    },
    {
      id: 'conqueror', type: 'title', range: [at('ch1', 4.9), at('ch1', 7.3)],
      label: 'Agreed fact 1', title: 'The claim',
      body: 'She claimed the Iron Throne. Behind her stood the Unsullied and the Dothraki riders. She commanded Drogon, her dragon.', width: 244, phoneWidth: 308,
    },
    { id: 'sky', type: 'center', range: [at('ch1', 12.5), at('ch2', 0.5)], text: 'The bells rang to signal surrender.', phoneWidth: 308 },
    {
      id: 'ch2', type: 'title', range: [at('ch2', 1.3), at('ch2', 4.3)],
      label: 'Agreed fact 2', title: 'The burning',
      body: 'She kept attacking. With Drogon she killed huge numbers of people in King’s Landing, soldiers and ordinary people alike.', width: 244, phoneWidth: 335,
    },
    {
      id: 'statue', type: 'title', range: [at('ch2', 5.9), at('ch2', 8.9)],
      label: 'Agreed fact 3', title: 'What Jon<br>saw',
      body: 'He saw the city destroyed. He saw Grey Worm, on her authority, execute soldiers who had already surrendered.', width: 244, phoneWidth: 308,
    },
    { id: 'water', type: 'center', range: [at('ch2', 9.9), at('ch3', 3.4)], text: 'She called it a liberation, and spoke of other lands.', phoneWidth: 240 },
    {
      id: 'ch3', type: 'title', range: [at('ch3', 5.6), at('ch3', 7.3)],
      label: 'Agreed fact 5', title: 'He asked<br>for mercy',
      body: 'For Tyrion, and for those who opposed her. As Jon understood her answer, she refused.', width: 244, phoneWidth: 320,
    },
    {
      id: 'column', type: 'title', range: [at('ch3', 7.6), at('ch3', 9.6)],
      label: 'Agreed facts 6 and 7', title: 'The throne<br>room',
      body: 'They were alone. She was not attacking him. He loved her and had sworn her loyalty. He stabbed her without warning.', width: 244, phoneWidth: 308,
    },
    {
      id: 'finale', type: 'title', range: [at('out', 3.9), at('return', 0.55)],
      label: 'The question', title: 'Was Jon Snow <br class="wide">justified?',
      body: 'Four voices will argue. Three judges will rule alone. No one adds up their answers. The last judgment is yours.', width: 244, phoneWidth: 320,
      bodyRange: [at('out', 3.9), at('finale', 3.1)],   // paragraph gives way to the buttons
    },
  ];

  /* The buttons are offered in the ruined hall. Scrolling on does the same as "Watch again". */
  const AGAIN_RANGE = [at('finale', 3.1), at('return', 0.55)];
  const AGAIN_MS = 5200;
  const HINT_AGAIN_RANGE = [at('out', 3.9), at('return', 4.84)];
  const TOUCH_RANGES = [[0, at('in', 1.2)], [at('out', 4.2), at('return', 0.9)], [at('return', 4.84), end + 1]];

  return { CHAPTERS, CARD_RANGES, RAIL_RANGE, SCENES, AGAIN_RANGE, AGAIN_MS, HINT_AGAIN_RANGE, TOUCH_RANGES };
}
