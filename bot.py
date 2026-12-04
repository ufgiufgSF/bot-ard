from playwright.sync_api import sync_playwright
from datetime import datetime, timedelta
import time
import os

# ============================================================
# CONFIGURATION
# ============================================================

URL = "https://services.ard.fr/fr/espaces-clients/etablissements/bergerac-biran/accueil.html"

IDENTIFIANT = os.environ["ARD_IDENTIFIANT"]
MOT_DE_PASSE = os.environ["ARD_MOT_DE_PASSE"]

JOURS_AUTORISES = {
    0: "Lundi",
    1: "Mardi",
    3: "Jeudi",
    4: "Vendredi"
}


# ============================================================
# OUTILS
# ============================================================

def attendre(page, secondes=1):
    page.wait_for_timeout(int(secondes * 1000))


def normaliser(texte):
    return " ".join(texte.split()).strip().lower()


def capture(page, nom):
    try:
        page.screenshot(
            path=nom,
            full_page=True
        )
        print(f"Capture créée : {nom}")
    except:
        pass


# ============================================================
# CONNEXION
# ============================================================

def cliquer_valider(page):

    print("Recherche du bouton Valider...")

    boutons = page.get_by_text(
        "Valider",
        exact=True
    )

    for i in range(boutons.count()):

        bouton = boutons.nth(i)

        try:
            if bouton.is_visible() and bouton.is_enabled():

                print("Bouton Valider trouvé.")

                bouton.click()

                attendre(page, 3)

                return True

        except:
            pass

    # Recherche de secours
    boutons_html = page.locator(
        "button, input[type='submit'], input[type='button']"
    )

    for i in range(boutons_html.count()):

        bouton = boutons_html.nth(i)

        try:

            tag = bouton.evaluate(
                "(el) => el.tagName"
            )

            if tag == "INPUT":
                texte = bouton.get_attribute("value") or ""
            else:
                texte = bouton.inner_text()

            if normaliser(texte) == "valider":

                print("Bouton Valider trouvé.")

                bouton.click()

                attendre(page, 3)

                return True

        except:
            pass

    print("Bouton Valider introuvable.")

    capture(page, "erreur_valider.png")

    return False


# ============================================================
# OUVRIR RESERVATION
# ============================================================

def ouvrir_reservation(page):

    print("Recherche de Réservation...")

    liens = page.get_by_text(
        "Réservation",
        exact=True
    )

    if liens.count() == 0:
        liens = page.get_by_text(
            "Reservation",
            exact=True
        )

    for i in range(liens.count()):

        lien = liens.nth(i)

        try:

            if lien.is_visible():

                print("Réservation trouvée.")

                lien.click()

                attendre(page, 3)

                return True

        except:
            pass

    print("Réservation introuvable.")

    capture(page, "erreur_reservation.png")

    return False


# ============================================================
# RECHERCHE DE LA DATE
# ============================================================

def trouver_date(page, date_cible):

    jour = date_cible.day
    mois = date_cible.month
    annee = date_cible.year

    print()
    print("========================================")
    print("RECHERCHE DE LA DATE")
    print("========================================")

    print(
        f"Date cible : {jour:02d}/{mois:02d}/{annee}"
    )

    # Formats numériques
    formats = [

        f"{jour:02d}/{mois:02d}/{annee}",
        f"{jour}/{mois}/{annee}",

        f"{jour:02d}/{mois:02d}",
        f"{jour}/{mois}",

        f"{jour:02d}-{mois:02d}-{annee}",
        f"{jour}-{mois}-{annee}",

        f"{jour:02d}-{mois:02d}",
        f"{jour}-{mois}",

        f"{jour:02d}.{mois:02d}.{annee}",
        f"{jour}.{mois}.{annee}",

        f"{jour:02d}.{mois:02d}",
        f"{jour}.{mois}"
    ]

    # ========================================================
    # RECHERCHE EXACTE
    # ========================================================

    for texte_recherche in formats:

        elements = page.get_by_text(
            texte_recherche,
            exact=True
        )

        for i in range(elements.count()):

            element = elements.nth(i)

            try:

                if element.is_visible():

                    print(
                        "Date trouvée :",
                        texte_recherche
                    )

                    return element

            except:
                pass

    # ========================================================
    # MOIS EN LETTRES
    # ========================================================

    mois_noms = {
        1: ["janvier", "janv"],
        2: ["février", "fevrier", "févr", "fevr"],
        3: ["mars"],
        4: ["avril", "avr"],
        5: ["mai"],
        6: ["juin"],
        7: ["juillet", "juil"],
        8: ["août", "aout", "aoû"],
        9: ["septembre", "sept"],
        10: ["octobre", "oct"],
        11: ["novembre", "nov"],
        12: ["décembre", "decembre", "déc", "dec"]
    }

    noms_mois = mois_noms[mois]

    cellules = page.locator("td, th")

    for i in range(cellules.count()):

        cellule = cellules.nth(i)

        try:

            if not cellule.is_visible():
                continue

            texte = " ".join(
                cellule.inner_text().split()
            )

            texte_bas = texte.lower()

            jour_present = (
                f"{jour:02d}" in texte_bas
                or f" {jour} " in f" {texte_bas} "
            )

            mois_present = any(
                nom in texte_bas
                for nom in noms_mois
            )

            if jour_present and mois_present:

                print(
                    f"Date trouvée dans le tableau : '{texte}'"
                )

                return cellule

        except:
            pass

    # ========================================================
    # RECHERCHE DANS LES TD / TH
    # ========================================================

    print(
        "Recherche dans les cellules du tableau..."
    )

    for i in range(cellules.count()):

        cellule = cellules.nth(i)

        try:

            if not cellule.is_visible():
                continue

            texte = " ".join(
                cellule.inner_text().split()
            )

            if not texte:
                continue

            jour_present = (
                f"{jour:02d}" in texte
                or f" {jour} " in f" {texte} "
                or texte.strip() == str(jour)
            )

            if not jour_present:
                continue

            mois_present = (
                f"/{mois:02d}" in texte
                or f"/{mois}" in texte
                or f"-{mois:02d}" in texte
                or f"-{mois}" in texte
                or f".{mois:02d}" in texte
                or f".{mois}" in texte
                or str(annee) in texte
            )

            if mois_present:

                print(
                    f"Cellule date candidate : '{texte}'"
                )

                return cellule

        except:
            pass

    # ========================================================
    # RECHERCHE DU JOUR SEUL
    # ========================================================

    print("Recherche du jour seul...")

    candidats = []

    for i in range(cellules.count()):

        element = cellules.nth(i)

        try:

            if not element.is_visible():
                continue

            texte = " ".join(
                element.inner_text().split()
            ).strip()

            if texte in [
                str(jour),
                f"{jour:02d}"
            ]:

                candidats.append(element)

        except:
            pass

    if candidats:

        print(
            f"{len(candidats)} candidat(s) trouvé(s) pour le jour {jour}."
        )

        return candidats[0]

    print("Date introuvable.")

    capture(
        page,
        "date_introuvable.png"
    )

    return None


# ============================================================
# TROUVER LIGNE MIDI
# ============================================================

def trouver_ligne_midi(page):

    print("Recherche de la ligne Midi...")

    lignes = page.locator("tr")

    for i in range(lignes.count()):

        ligne = lignes.nth(i)

        try:

            if not ligne.is_visible():
                continue

            texte = normaliser(
                ligne.inner_text()
            )

            if "midi" in texte:

                print("Ligne Midi trouvée.")

                return ligne

        except:
            pass

    print("Ligne Midi introuvable.")

    return None


# ============================================================
# TROUVER CELLULE MIDI / DATE
# ============================================================

def trouver_cellule(ligne_midi, date_element):

    try:

        date_cell = date_element.locator(
            "xpath=ancestor::th[1]"
        )

        if date_cell.count() == 0:

            date_cell = date_element.locator(
                "xpath=ancestor::td[1]"
            )

        if date_cell.count() == 0:

            tag = date_element.evaluate(
                "(el) => el.tagName"
            )

            if tag in ["TD", "TH"]:
                date_cell = date_element

        if date_cell.count() == 0:

            print(
                "Impossible de déterminer la colonne."
            )

            return None

        colonne = date_cell.evaluate(
            """el => {
                const parent = el.parentElement;

                if (!parent)
                    return -1;

                return Array.from(
                    parent.children
                ).indexOf(el);
            }"""
        )

        print(
            "Colonne de la date :",
            colonne
        )

        cellules = ligne_midi.locator(
            ":scope > td, :scope > th"
        )

        if (
            colonne >= 0
            and colonne < cellules.count()
        ):

            cellule = cellules.nth(
                colonne
            )

            print(
                "Cellule Midi / date trouvée."
            )

            return cellule

    except Exception as e:

        print(
            "Erreur recherche cellule :",
            e
        )

    return None


# ============================================================
# TROUVER LE PETIT CARRE GRIS
# ============================================================

def trouver_carre_gris(cellule):

    print()
    print(
        "Recherche du petit carré gris..."
    )

    # Checkbox classique
    checkbox = cellule.locator(
        "input[type='checkbox']"
    )

    for i in range(checkbox.count()):

        element = checkbox.nth(i)

        try:

            if element.is_visible():

                print(
                    "Checkbox trouvée."
                )

                return element

        except:
            pass

    # Éléments interactifs
    elements = cellule.locator(
        "button, label, a, "
        "[role='checkbox'], "
        "[role='button'], "
        "[onclick]"
    )

    candidats = []

    for i in range(elements.count()):

        element = elements.nth(i)

        try:

            if not element.is_visible():
                continue

            box = element.bounding_box()

            if not box:
                continue

            largeur = box["width"]
            hauteur = box["height"]

            ratio = largeur / hauteur

            if (
                5 <= largeur <= 60
                and
                5 <= hauteur <= 60
                and
                0.65 <= ratio <= 1.5
            ):

                score = 0

                tag = element.evaluate(
                    "(el) => el.tagName"
                )

                role = (
                    element.get_attribute(
                        "role"
                    )
                    or ""
                )

                curseur = element.evaluate(
                    """el =>
                        getComputedStyle(el).cursor
                    """
                )

                if tag in [
                    "INPUT",
                    "BUTTON",
                    "LABEL"
                ]:
                    score += 5

                if role in [
                    "checkbox",
                    "button"
                ]:
                    score += 5

                if curseur == "pointer":
                    score += 5

                candidats.append(
                    (score, element)
                )

        except:
            pass

    candidats.sort(
        key=lambda x: x[0],
        reverse=True
    )

    if candidats:

        print(
            "Petit carré trouvé."
        )

        return candidats[0][1]

    # Recherche générale
    tous = cellule.locator("*")

    for i in range(tous.count()):

        element = tous.nth(i)

        try:

            if not element.is_visible():
                continue

            box = element.bounding_box()

            if not box:
                continue

            largeur = box["width"]
            hauteur = box["height"]

            if not (
                5 <= largeur <= 50
                and
                5 <= hauteur <= 50
            ):
                continue

            ratio = largeur / hauteur

            if not (
                0.75 <= ratio <= 1.33
            ):
                continue

            curseur = element.evaluate(
                """el =>
                    getComputedStyle(el).cursor
                """
            )

            if curseur == "pointer":

                print(
                    "Petit élément cliquable trouvé."
                )

                return element

        except:
            pass

    print(
        "Petit carré introuvable."
    )

    try:

        cellule.screenshot(
            path="cellule_debug.png"
        )

        with open(
            "cellule_debug.html",
            "w",
            encoding="utf-8"
        ) as f:

            f.write(
                cellule.inner_html()
            )

    except:
        pass

    return None


# ============================================================
# CLIQUER SUR LE CARRE
# ============================================================

def cliquer_carre(cellule):

    carre = trouver_carre_gris(
        cellule
    )

    if not carre:

        print(
            "Le petit carré n'a pas été trouvé."
        )

        return False

    try:

        print(
            "Clic sur le petit carré..."
        )

        type_element = (
            carre.get_attribute("type")
            or ""
        ).lower()

        if type_element == "checkbox":

            carre.check(
                force=True
            )

        else:

            carre.click(
                force=True,
                timeout=5000
            )

        attendre(
            cellule.page,
            1
        )

        print(
            "Petit carré cliqué."
        )

        return True

    except Exception as e:

        print(
            "Erreur clic carré :",
            e
        )

        return False


# ============================================================
# VALIDATION
# ============================================================

def valider_reservation(page):

    print(
        "Recherche de VALIDER LA RÉSERVATION..."
    )

    boutons = page.get_by_text(
        "VALIDER LA RÉSERVATION",
        exact=True
    )

    visibles = []

    for i in range(boutons.count()):

        bouton = boutons.nth(i)

        try:

            if (
                bouton.is_visible()
                and
                bouton.is_enabled()
            ):

                visibles.append(
                    bouton
                )

        except:
            pass

    if not visibles:

        print(
            "Bouton VALIDER LA RÉSERVATION introuvable."
        )

        return False

    print(
        "Premier VALIDER LA RÉSERVATION."
    )

    visibles[0].click()

    attendre(
        page,
        1
    )

    # Deuxième validation
    boutons = page.get_by_text(
        "VALIDER LA RÉSERVATION",
        exact=True
    )

    visibles = []

    for i in range(boutons.count()):

        bouton = boutons.nth(i)

        try:

            if (
                bouton.is_visible()
                and
                bouton.is_enabled()
            ):

                visibles.append(
                    bouton
                )

        except:
            pass

    if not visibles:

        print(
            "Deuxième validation introuvable."
        )

        return False

    print(
        "Deuxième VALIDER LA RÉSERVATION."
    )

    visibles[-1].click()

    attendre(
        page,
        2
    )

    return True


# ============================================================
# ACTUALISER
# ============================================================

def actualiser(page):

    print(
        "Recherche de ACTUALISER..."
    )

    bouton = page.get_by_text(
        "ACTUALISER",
        exact=True
    )

    for i in range(bouton.count()):

        element = bouton.nth(i)

        try:

            if (
                element.is_visible()
                and
                element.is_enabled()
            ):

                element.click()

                attendre(
                    page,
                    2
                )

                print(
                    "Actualisation effectuée."
                )

                return True

        except:
            pass

    print(
        "ACTUALISER introuvable."
    )

    return False


# ============================================================
# VERIFICATION FINALE
# ============================================================

def verifier_reservation(page):

    texte = normaliser(
        page.locator("body").inner_text()
    )

    if "demande en attente de traitement" in texte:

        print()
        print("========================================")
        print("RESERVATION EFFECTUEE")
        print("Demande en attente de traitement")
        print("========================================")

        return True

    print(
        "Confirmation finale non trouvée."
    )

    capture(
        page,
        "verification_finale.png"
    )

    return False


# ============================================================
# PROGRAMME PRINCIPAL
# ============================================================

def main():

    maintenant = datetime.now()

    # ========================================================
    # CALCUL DE LA DATE À RÉSERVER
    # ========================================================

    # Lundi  -> Mardi
    # Mardi  -> Mercredi
    # Mercredi -> Jeudi
    # Jeudi  -> Vendredi
    # Vendredi -> Lundi
    #
    # Samedi / Dimanche ne sont normalement pas lancés.

    if maintenant.weekday() == 4:

        # Vendredi
        date_reservation = (
            maintenant + timedelta(days=3)
        )

    else:

        # Tous les autres jours
        date_reservation = (
            maintenant + timedelta(days=1)
        )

    print()
    print("========================================")
    print("BOT ARD")
    print("========================================")

    print(
        "Aujourd'hui :",
        maintenant.strftime("%d/%m/%Y")
    )

    print(
        "Date à réserver :",
        date_reservation.strftime("%d/%m/%Y")
    )

    print(
        "Jour :",
        date_reservation.strftime("%A")
    )

    # ========================================================
    # VERIFICATION DU JOUR
    # ========================================================

    if date_reservation.weekday() not in JOURS_AUTORISES:

        print(
            "Pas de repas prévu pour cette date."
        )

        return

    print(
        "Repas prévu :",
        JOURS_AUTORISES[
            date_reservation.weekday()
        ]
    )

    # ========================================================
    # NAVIGATEUR
    # ========================================================

    with sync_playwright() as p:

        navigateur = p.chromium.launch(
            headless=True
        )

        page = navigateur.new_page(
            viewport={
                "width": 1400,
                "height": 900
            }
        )

        try:

            # =================================================
            # 1. OUVERTURE DU SITE
            # =================================================

            print(
                "\nOuverture du site..."
            )

            page.goto(
                URL,
                wait_until="domcontentloaded",
                timeout=30000
            )

            attendre(
                page,
                2
            )

            # =================================================
            # 2. CHAMPS DE CONNEXION
            # =================================================

            print(
                "Recherche des champs..."
            )

            inputs = page.locator(
                "input"
            )

            identifiant = None
            password = None

            for i in range(inputs.count()):

                champ = inputs.nth(i)

                try:

                    type_champ = (
                        champ.get_attribute(
                            "type"
                        )
                        or ""
                    ).lower()

                    if type_champ == "password":

                        password = champ

                    elif (
                        type_champ in [
                            "",
                            "text"
                        ]
                        and
                        identifiant is None
                    ):

                        identifiant = champ

                except:
                    pass

            if not identifiant:

                print(
                    "Champ identifiant introuvable."
                )

                return

            if not password:

                print(
                    "Champ mot de passe introuvable."
                )

                return

            identifiant.fill(
                IDENTIFIANT
            )

            password.fill(
                MOT_DE_PASSE
            )

            print(
                "Identifiants remplis."
            )

            # =================================================
            # 3. CONNEXION
            # =================================================

            if not cliquer_valider(page):

                return

            # =================================================
            # 4. RESERVATION
            # =================================================

            if not ouvrir_reservation(page):

                return

            # =================================================
            # 5. DATE
            # =================================================

            date_element = trouver_date(
                page,
                date_reservation
            )

            if not date_element:

                print(
                    "Arrêt : date introuvable."
                )

                return

            # =================================================
            # 6. LIGNE MIDI
            # =================================================

            ligne_midi = trouver_ligne_midi(
                page
            )

            if not ligne_midi:

                print(
                    "Arrêt : ligne Midi introuvable."
                )

                return

            # =================================================
            # 7. CELLULE
            # =================================================

            cellule = trouver_cellule(
                ligne_midi,
                date_element
            )

            if not cellule:

                print(
                    "Arrêt : cellule introuvable."
                )

                return

            # =================================================
            # 8. PETIT CARRE
            # =================================================

            if not cliquer_carre(cellule):

                print(
                    "Arrêt : petit carré introuvable."
                )

                return

            # =================================================
            # 9. VALIDATION
            # =================================================

            if not valider_reservation(page):

                print(
                    "La réservation n'a pas été validée."
                )

                return

            # =================================================
            # 10. ACTUALISER
            # =================================================

            actualiser(page)

            # =================================================
            # 11. VERIFICATION
            # =================================================

            verifier_reservation(page)

            time.sleep(3)

        except Exception as e:

            print()
            print("========================================")
            print("ERREUR")
            print("========================================")

            print(e)

            capture(
                page,
                "erreur_generale.png"
            )

        finally:

            navigateur.close()


# ============================================================
# LANCEMENT
# ============================================================

if __name__ == "__main__":
    main()