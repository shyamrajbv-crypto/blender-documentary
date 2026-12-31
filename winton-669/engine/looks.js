// Lighting + grade presets. Numbers were tuned together: change exposure last.
const n = v => { const l = Math.hypot(...v); return v.map(x => x / l); };
export const LOOKS = {
  // Overcast, misty daylight with a low warm sun behind the haze. Lamps still read.
  day: { sunDir: n([.80, .40, -.56]), sunColor: 0xffdfb8, sunIntensity: 3.3, env: 1.55, fog: [.66, .735, .775], density: .0046, glow: [1, .78, .52],
    zenith: [.62, .84, 1.12], cloud: [1.75, 1.80, 1.86], sky: 1, exposure: .64, beam: 1, bloom: [.38, .70, 1.9], sat: 1.19, contrast: .62, shadowTint: [-.014, .008, .020], highTint: [.050, .016, -.034] },
  goldenHour: { sunDir: n([.86, .20, -.47]), sunColor: 0xffb066, sunIntensity: 4.2, env: 1.05, fog: [.70, .56, .44], density: .0050, glow: [1.5, .82, .36],
    zenith: [.38, .52, .78], cloud: [1.75, 1.22, .86], sky: .9, exposure: .66, beam: 1, bloom: [.44, .74, 1.9], sat: 1.16, contrast: .62, shadowTint: [-.012, .004, .026], highTint: [.060, .018, -.040] },
  dusk: { sunDir: n([.88, .12, -.46]), sunColor: 0xff8a50, sunIntensity: 1.1, env: .62, fog: [.25, .29, .40], density: .0060, glow: [.9, .42, .22],
    zenith: [.07, .11, .25], cloud: [.34, .32, .42], sky: .5, exposure: .95, beam: .62, bloom: [.50, .76, 1.35], sat: 1.14, contrast: .60, shadowTint: [-.012, .004, .030], highTint: [.050, .014, -.030] },
  // Moonlit rather than black: a night frame still needs a readable fill.
  night: { sunDir: n([-.45, .62, -.64]), sunColor: 0x9db8ff, sunIntensity: .55, env: .42, fog: [.050, .075, .120], density: .0075, glow: [.10, .13, .20],
    zenith: [.010, .018, .045], cloud: [.050, .062, .095], sky: .08, exposure: 1.45, beam: .34, bloom: [.62, .80, 1.0], sat: 1.12, contrast: .55, shadowTint: [-.010, .002, .030], highTint: [.050, .016, -.030] },
};
