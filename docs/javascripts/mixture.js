// Change the predicted cell mix while keeping the observed reads fixed.
(() => {
  const slider = document.getElementById("ot-share");
  if (!slider) return;
  const put = (id, text) => { document.getElementById(id).textContent = text; };
  const signed = x => String(x).replace("-", "−");
  function update() {
    const a = Number(slider.value);
    const site = (60 * a + 80 * (100 - a)) / 100;
    const expected = site - 75;
    const residual = -10 - expected;
    const difference = Math.abs(residual);
    const units = difference === 1 ? "point" : "points";
    put("ot-state-a", `A · ${a}%`);
    put("ot-state-b", `B · ${100 - a}%`);
    slider.setAttribute("aria-valuetext", `${a}% type A, ${100 - a}% type B`);
    document.querySelector(".ot-mix-bar div").style.width = a + "%";
    put("ot-expected", `${site}% − 75% = ${signed(expected)} pp`);
    put("ot-residual", `−10 − (${signed(expected)}) = ${signed(residual)} pp`);
    put("ot-meaning", residual === 0 ? "The measured difference matches the prediction." :
      `The measured difference is ${difference} ${units} ${residual < 0 ? "below" : "above"} the prediction.`);
  }
  slider.disabled = false;
  slider.addEventListener("input", update);
  update();
})();
