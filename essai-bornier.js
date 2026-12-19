/*
 * essai-bornier.js — le pupitre d'essai.
 *
 * Démarre le vrai bornier, attend qu'une appli se présente, apprend un
 * bouton sur un de ses réglages, le tourne, puis réapprend le MÊME bouton
 * sur l'autre réglage.
 *
 * Il ne connaît pas l'appli : il lit ce qu'elle déclare, rien d'autre.
 * Lancé par essai-bornier.py, qui regarde ce que l'appli en fait.
 *
 *     node essai-bornier.js <bornier.js> <nom de l'appli>
 */

"use strict";

const chemin = process.argv[2];
const NOM = process.argv[3] || "Variateur";
const BOUTON = "cc:1:21";

const WebSocket = require("ws");
const bornier = require(chemin);
const attendre = ms => new Promise(r => setTimeout(r, ms));
/* le bornier écrit aussi son journal sur la sortie : on se marque */
const MARQUE = "@essai ";
const dire = o => console.log(MARQUE + JSON.stringify(o));

(async function () {
  bornier.demarrer();
  await attendre(300);

  const l = new WebSocket("ws://127.0.0.1:" + bornier.PORT);
  const etats = [];
  l.on("message", d => { try { etats.push(JSON.parse(d.toString())); } catch (e) { } });
  await new Promise(r => l.on("open", r));
  const parle = o => l.send(JSON.stringify(o));
  const dernier = () => etats[etats.length - 1];
  parle({ quoi: "surface", nom: "pupitre d'essai" });

  /* --- on attend que l'appli vienne se présenter d'elle-même ------- */
  let appli = null;
  for (let i = 0; i < 100 && !appli; i++) {
    await attendre(200);
    const e = dernier();
    appli = e && (e.applis || []).find(a => a.nom === NOM);
  }
  if (!appli) {
    dire({ etape: "personne", attendu: NOM });
    process.exit(1);
  }
  dire({ etape: "vue", appli: appli.nom, reglages: appli.reglages });

  /* --- un bouton, deux réglages, aucune ligne entre les deux ------- */
  for (const reglage of appli.reglages.map(r => r.nom)) {
    parle({ quoi: "apprendre" });
    await attendre(200);
    parle({ quoi: "commande", id: BOUTON, valeur: 0.5 });
    await attendre(250);
    const capte = (dernier() || {}).captee;
    parle({ quoi: "associer", appli: NOM, reglage });
    await attendre(300);
    dire({ etape: "appris", reglage, capte });

    for (const v of [0, 1]) {
      parle({ quoi: "commande", id: BOUTON, valeur: v });
      await attendre(400);
    }
    dire({ etape: "tourne", reglage });
  }

  await attendre(300);
  dire({ etape: "fini" });
  process.exit(0);
})();
