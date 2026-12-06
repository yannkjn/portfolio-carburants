# 💻 Aide-mémoire Terminal

## Streamlit — dashboard

| Commande | À quoi ça sert |
|---|---|
| `cd ~/Documents/portfolio-carburants` | Aller dans le dossier du projet |
| `python3 -m streamlit run app.py` | Lancer le dashboard (ouvre http://localhost:8501) |
| `Ctrl + C` | Arrêter le dashboard dans le Terminal |

## Git — versionner et publier

| Commande | À quoi ça sert |
|---|---|
| `git status` | Voir l'état : fichiers modifiés, en attente |
| `git add .` | Préparer tous les changements pour le commit |
| `git commit -m "message"` | Photographier l'état du projet |
| `git push` | Envoyer les commits sur GitHub |
| `git log --oneline` | Historique des commits, une ligne chacun |
| `git diff` | Voir le détail des modifications non enregistrées |

### Le rituel après chaque modification du dashboard

```bash
git add .
git commit -m "Description courte du changement"
git push
```

## Naviguer dans le Terminal

| Commande | À quoi ça sert |
|---|---|
| `ls` | Lister les fichiers du dossier courant |
| `ls -la` | Liste complète (fichiers cachés inclus) |
| `cd <dossier>` | Entrer dans un dossier |
| `cd ..` | Remonter au dossier parent |
| `pwd` | Afficher le dossier courant |

## Raccourcis macOS utiles

| Raccourci | À quoi ça sert |
|---|---|
| `Cmd + V` | Coller dans le Terminal (pas Ctrl + V !) |
| `Cmd + K` | Nettoyer la fenêtre du Terminal |
| `↑` / `↓` | Revenir aux commandes précédentes |
| `Tab` | Compléter un nom de fichier automatiquement |
