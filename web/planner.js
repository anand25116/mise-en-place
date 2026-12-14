// Mise en Place planner, ported line for line from planner/plan.py (plan_shared).
// tests/test_planner.py runs both on the same families and checks the plans match.
(function (root) {
  "use strict";
  var MAX_SAME = 2;

  function load(doc) {
    return doc.recipes.map(function (r) {
      return { id: r[0], title: r[1], rating: r[2], n: r[3], mask: r[4], veg: !!(r[5] & 1), vegan: !!(r[5] & 2),
               unparsed: !!(r[5] & 4), main: r[6], style: r[7], ings: r[8], url: r[9],
               pop: r[2] + Math.log10(r[3]) };
    });
  }

  function maskOf(allergies, names) {
    var m = 0;
    allergies.forEach(function (a) { var i = names.indexOf(a); if (i >= 0) m |= 1 << i; });
    return m;
  }

  // member: {diet: "omnivore"|"vegetarian"|"vegan", mask: allergen bitmask}
  function eligible(m, r) {
    if (m.mask && (r.unparsed || (r.mask & m.mask))) return false;
    if (m.diet === "vegan") return r.vegan;
    if (m.diet === "vegetarian") return r.veg;
    return true;
  }

  function planShared(family, pool, opts) {
    var days = (opts && opts.days) || 7, reuse = !(opts && opts.reuse === false);
    var bought = new Set(), used = new Set(), week = [], nMain = {}, nStyle = {};
    for (var d = 0; d < days; d++) {
      var left = family.map(function (_, i) { return i; }), dishes = [];
      while (left.length) {
        var best = null, bestS = null, bestCov = null;
        for (var k = 0; k < pool.length; k++) {
          var r = pool[k];
          if (used.has(r.id)) continue;
          if ((r.main && (nMain[r.main] || 0) >= MAX_SAME) || (r.style && (nStyle[r.style] || 0) >= MAX_SAME)) continue;
          var cov = left.filter(function (i) { return eligible(family[i], r); });
          if (!cov.length) continue;
          var s = cov.length * 100 + r.pop;
          if (reuse) {
            var have = 0;
            for (var j = 0; j < r.ings.length; j++) if (bought.has(r.ings[j])) have++;
            s += 3 * have - (r.ings.length - have);
          }
          if (bestS === null || s > bestS) { best = r; bestS = s; bestCov = cov; }
        }
        if (!best) break;  // nothing left that this person can eat
        dishes.push({ id: best.id, title: best.title, url: best.url, for: bestCov.slice() });
        used.add(best.id);
        if (best.main) nMain[best.main] = (nMain[best.main] || 0) + 1;
        if (best.style) nStyle[best.style] = (nStyle[best.style] || 0) + 1;
        best.ings.forEach(function (i) { bought.add(i); });
        left = left.filter(function (i) { return bestCov.indexOf(i) < 0; });
      }
      week.push(dishes);
    }
    var groceries = Array.from(bought).sort(function (a, b) { return a - b; });
    return { week: week, groceries: groceries, n_groceries: groceries.length,
             dishes_per_night: week.reduce(function (a, d) { return a + d.length; }, 0) / days,
             pool_per_person: family.map(function (m) { return pool.filter(function (r) { return eligible(m, r); }).length; }) };
  }

  var api = { load: load, maskOf: maskOf, eligible: eligible, planShared: planShared };
  if (typeof module !== "undefined" && module.exports) module.exports = api; else root.MisePlanner = api;
})(this);
