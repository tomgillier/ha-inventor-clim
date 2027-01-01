# Clim Inventor (locale) — Home Assistant

Pilotage **100 % local** des climatiseurs **Inventor Comfort** (module Wi-Fi Tuya,
protocole 3.5), sans cloud. Faite pour remplacer Tuya Local sur ces clims, avec une
configuration qui ne s'abîme pas :

- **Recherche sur le réseau** : les clims sont listées avec leur IP, il ne reste qu'à
  donner un nom et la clé locale.
- **Reprise depuis Tuya Local** en un clic : l'entrée Tuya Local est désactivée (pas
  supprimée) et ses entités sont reprises **avec le même `entity_id`, le même historique
  et la même pièce**. Les tableaux de bord et automatisations continuent de marcher.
- **Reconfigurer** (menu ⋮ de l'appareil) : changer l'IP, la clé ou le protocole sans
  supprimer l'appareil. IP laissée vide = recherche automatique. Une case permet
  d'enregistrer même si la clim ne répond pas.
- **Suivi automatique de l'IP** : après 3 lectures sans réponse (~45 s), la clim est
  recherchée par son identifiant ; la nouvelle IP n'est retenue que si la clim y répond
  **avec sa clé locale** (impossible de se tromper d'appareil, contrairement au problème
  qui a fait désactiver cette fonction dans Tuya Local, make-all/tuya-local#5713).
  Si elle reste introuvable, une alerte apparaît dans *Paramètres › Réparations*.
- Les formulaires gardent ce qui a été saisi en cas d'erreur : plus besoin de tout
  recommencer.

## Entités

| Entité | Rôle |
|---|---|
| `climate` | marche/arrêt, mode (auto, froid, déshumidification, chaud, ventilation), consigne 16–30 °C, ventilation, oscillation verticale et horizontale |
| `switch` | silencieux, veille, ioniseur (health), turbo, hors-gel, auto-nettoyage, anti-moisissure, chauffage d'appoint |
| `select` | position du volet vertical et horizontal, détection de présence |
| `light` | écran de la clim |
| `binary_sensor` | défaut signalé (attribut `code_defaut`) |
| `sensor` | PM2.5 (désactivé par défaut : absent sur la plupart des modèles) |

Celsius uniquement. Modèles reconnus (productKey) : `keycnvksyhjcrg8t` (Comfort MFV),
`9xvzf8c0bg33eenj`.

## Installation (Marketplace de Home Assistant ≥ 2026.11)

1. *Paramètres › Marketplace* › **Ajouter depuis un lien** › `tomgillier/ha-inventor-clim`.
2. Installer, redémarrer Home Assistant.
3. *Paramètres › Appareils et services* › **Ajouter une intégration** › *Clim Inventor (locale)*.

### Passer de Tuya Local à cette intégration

Choisir **Reprendre une clim de Tuya Local**, puis la clim : c'est tout. Pour revenir
en arrière : supprimer l'entrée Clim Inventor, réactiver l'entrée Tuya Local.

### Clé locale

Elle est lue dans l'entrée Tuya Local lors d'une reprise. Sinon : `python -m tinytuya
wizard` (compte développeur Tuya IoT) ou l'onglet « Appareils » de la plateforme Tuya IoT.

## Développement

```bash
pip install pytest-homeassistant-custom-component tinytuya==1.21.2 ruff
ruff check . && ruff format --check . && pytest
```

La CI exécute ces trois commandes (`ruff check .`, `ruff format --check .`, `pytest -q`).
Si `ruff format --check` échoue, corriger le formatage avec `ruff format .`.

Le dépôt de travail est sur un GitLab privé ; GitHub en est le miroir lu par
le Marketplace. Une version = un tag `vX.Y.Z` + une release GitHub, avec la même
version dans `manifest.json`.

## Crédits

Correspondance des DP reprise de [Tuya Local](https://github.com/make-all/tuya-local)
(MIT, Jason Rumney et contributeurs, voir `NOTICE`). Communication locale :
[tinytuya](https://github.com/jasonacox/tinytuya).
