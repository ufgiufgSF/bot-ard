import os
import json
import traceback
from datetime import datetime, timedelta
from http.server import BaseHTTPRequestHandler

from playwright.sync_api import sync_playwright


URL = "https://services.ard.fr/fr/espaces-clients/etablissements/bergerac-biran/accueil.html"

IDENTIFIANT = os.environ.get("ARD_IDENTIFIANT")
MOT_DE_PASSE = os.environ.get("ARD_MOT_DE_PASSE")


JOURS_AUTORISES = {
    0: "Lundi",
    1: "Mardi",
    3: "Jeudi",
    4: "Vendredi",
}


def log(message):
    print(f"[ARD] {message}", flush=True)


def normaliser(texte):
    return " ".join(
        str(texte or "")
        .replace("\xa0", " ")
        .split()
    ).strip().lower()


def attendre(page, secondes=1):
    page.wait_for_timeout(secondes * 1000)


def calculer_date_reservation():
    maintenant = datetime.now()
    jour = maintenant.weekday()

    # Vendredi -> lundi
    if jour == 4:
        return maintenant + timedelta(days=3)

    # Samedi -> lundi
    if jour == 5:
        return maintenant + timedelta(days=2)

    # Dimanche -> lundi
    if jour == 6:
        return maintenant + timedelta(days=1)

    return maintenant + timedelta(days=1)


def cliquer_valider(page):
    log("Recherche du bouton Valider...")

    selectors = [
        "button",
        "input[type='submit']",
        "input[type='button']",
        "a",
    ]

    for selector in selectors:
        try:
            elements = page.locator(selector)

            for i in range(elements.count()):
                element = elements.nth(i)

                if not element.is_visible():
                    continue

                try:
                    texte = normaliser(element.inner_text())
                except Exception:
                    texte = ""

                if not texte:
                    texte = normaliser(
                        element.get_attribute("value") or ""
                    )

                if texte == "valider":
                    element.click()
                    log("Bouton Valider cliqué.")
                    return True

        except Exception:
            continue

    return False


def ouvrir_reservation(page):
    log("Recherche de Réservation...")

    elements = page.locator(
        "a, button, [role='button']"
    )

    try:
        for i in range(elements.count()):
            element = elements.nth(i)

            if not element.is_visible():
                continue

            texte = normaliser(element.inner_text())

            if texte in ("réservation", "reservation"):
                element.click()
                attendre(page, 2)
                log("Réservation ouverte.")
                return True

    except Exception:
        pass

    return False


def trouver_date(page, date_cible):
    jour = date_cible.day
    mois = date_cible.month
    annee = date_cible.year

    mois_fr = [
        "",
        "janvier",
        "février",
        "mars",
        "avril",
        "mai",
        "juin",
        "juillet",
        "août",
        "septembre",
        "octobre",
        "novembre",
        "décembre",
    ]

    recherches = [
        f"{jour:02d}/{mois:02d}/{annee}",
        f"{jour}/{mois}/{annee}",
        f"{jour:02d}/{mois:02d}",
        f"{jour}/{mois}",
        f"{jour} {mois_fr[mois]} {annee}",
        f"{jour} {mois_fr[mois]}",
    ]

    elements = page.locator("td, th")

    for recherche in recherches:
        recherche = normaliser(recherche)

        try:
            for i in range(elements.count()):
                element = elements.nth(i)

                if not element.is_visible():
                    continue

                texte = normaliser(element.inner_text())

                if texte == recherche:
                    log(f"Date trouvée : {recherche}")
                    return element

        except Exception:
            continue

    # Dernier recours : numéro du jour
    try:
        for i in range(elements.count()):
            element = elements.nth(i)

            if not element.is_visible():
                continue

            if normaliser(element.inner_text()) == str(jour):
                log(f"Jour trouvé : {jour}")
                return element

    except Exception:
        pass

    return None


def trouver_ligne_midi(page):
    lignes = page.locator("tr")

    try:
        for i in range(lignes.count()):
            ligne = lignes.nth(i)

            if not ligne.is_visible():
                continue

            texte = normaliser(ligne.inner_text())

            if "midi" in texte:
                log("Ligne Midi trouvée.")
                return ligne

    except Exception:
        pass

    return None


def trouver_cellule(ligne_midi, date_element):
    if not ligne_midi or not date_element:
        return None

    try:
        cellule_date = date_element.locator(
            "xpath=ancestor::td[1]"
        )

        if cellule_date.count() == 0:
            cellule_date = date_element.locator(
                "xpath=ancestor::th[1]"
            )

        if cellule_date.count() == 0:
            return None

        index = cellule_date.evaluate(
            """
            el => {
                const parent = el.parentElement;
                return Array.from(parent.children).indexOf(el);
            }
            """
        )

        cellules = ligne_midi.locator("td, th")

        if 0 <= index < cellules.count():
            log(f"Cellule trouvée à la colonne {index}.")
            return cellules.nth(index)

    except Exception as e:
        log(f"Erreur cellule : {e}")

    return None


def trouver_carre(cellule):
    if not cellule:
        return None

    # Checkbox/radio
    try:
        elements = cellule.locator(
            "input[type='checkbox'], input[type='radio']"
        )

        for i in range(elements.count()):
            element = elements.nth(i)

            if element.is_visible():
                return element

    except Exception:
        pass

    # Éléments interactifs
    selectors = [
        "[role='checkbox']",
        "[role='radio']",
        "button",
        "label",
        "span",
        "div",
        "a",
    ]

    for selector in selectors:
        try:
            elements = cellule.locator(selector)

            for i in range(elements.count()):
                element = elements.nth(i)

                if not element.is_visible():
                    continue

                box = element.bounding_box()

                if not box:
                    continue

                largeur = box["width"]
                hauteur = box["height"]

                if (
                    8 <= largeur <= 60
                    and 8 <= hauteur <= 60
                    and abs(largeur - hauteur) <= 12
                ):
                    return element

        except Exception:
            continue

    return None


def cliquer_carre(cellule):
    log("Recherche du carré de sélection...")

    carre = trouver_carre(cellule)

    if not carre:
        log("Carré introuvable.")
        return False

    try:
        carre.scroll_into_view_if_needed()
    except Exception:
        pass

    try:
        carre.click(force=True)
        log("Carré sélectionné.")
        return True

    except Exception as e:
        log(f"Erreur clic carré : {e}")

        try:
            carre.evaluate(
                """
                el => el.click()
                """
            )
            log("Carré sélectionné avec JavaScript.")
            return True

        except Exception:
            return False


def cliquer_texte(page, texte_recherche):
    cible = normaliser(texte_recherche)

    selectors = [
        "button",
        "input[type='submit']",
        "input[type='button']",
        "a",
    ]

    for selector in selectors:
        try:
            elements = page.locator(selector)

            for i in range(elements.count()):
                element = elements.nth(i)

                if not element.is_visible():
                    continue

                try:
                    texte = normaliser(element.inner_text())
                except Exception:
                    texte = ""

                if not texte:
                    texte = normaliser(
                        element.get_attribute("value") or ""
                    )

                if cible in texte:
                    element.click()
                    return True

        except Exception:
            continue

    return False


def valider_reservation(page):
    log("Première validation...")

    if not cliquer_texte(
        page,
        "VALIDER LA RÉSERVATION"
    ):
        return False

    attendre(page, 1)

    log("Deuxième validation...")

    if not cliquer_texte(
        page,
        "VALIDER LA RÉSERVATION"
    ):
        return False

    attendre(page, 2)

    return True


def actualiser(page):
    log("Actualisation...")

    try:
        if cliquer_texte(page, "ACTUALISER"):
            attendre(page, 2)
            return True
    except Exception:
        pass

    return False


def verifier(page):
    try:
        texte = normaliser(
            page.locator("body").inner_text()
        )

        return (
            "demande en attente de traitement"
            in texte
        )

    except Exception:
        return False


def executer():
    if not IDENTIFIANT:
        raise RuntimeError(
            "Variable ARD_IDENTIFIANT absente."
        )

    if not MOT_DE_PASSE:
        raise RuntimeError(
            "Variable ARD_MOT_DE_PASSE absente."
        )

    date_cible = calculer_date_reservation()

    log(
        "Date cible : "
        + date_cible.strftime("%d/%m/%Y")
    )

    # Mercredi, samedi et dimanche ne sont pas réservés.
    if date_cible.weekday() not in JOURS_AUTORISES:
        return {
            "success": True,
            "message": "Aucune réservation nécessaire.",
            "date": date_cible.strftime("%d/%m/%Y"),
        }

    with sync_playwright() as p:

        browser = p.chromium.launch(
            headless=True,
            args=[
                "--no-sandbox",
                "--disable-setuid-sandbox",
                "--disable-dev-shm-usage",
                "--disable-gpu",
                "--no-zygote",
            ],
        )

        page = browser.new_page(
            viewport={
                "width": 1440,
                "height": 1000,
            }
        )

        try:
            log("Ouverture du site...")

            page.goto(
                URL,
                wait_until="domcontentloaded",
                timeout=60000,
            )

            attendre(page, 2)

            # Recherche des champs
            inputs = page.locator("input")

            identifiant = None
            mot_de_passe = None

            for i in range(inputs.count()):
                element = inputs.nth(i)

                try:
                    type_input = (
                        element.get_attribute("type")
                        or "text"
                    ).lower()

                    if type_input == "password":
                        mot_de_passe = element

                    elif type_input in ("text", "email"):
                        if identifiant is None:
                            identifiant = element

                except Exception:
                    continue

            if not identifiant:
                raise RuntimeError(
                    "Champ identifiant introuvable."
                )

            if not mot_de_passe:
                raise RuntimeError(
                    "Champ mot de passe introuvable."
                )

            identifiant.fill(IDENTIFIANT)
            mot_de_passe.fill(MOT_DE_PASSE)

            log("Identifiants remplis.")

            if not cliquer_valider(page):
                raise RuntimeError(
                    "Bouton Valider introuvable."
                )

            attendre(page, 3)

            if not ouvrir_reservation(page):
                raise RuntimeError(
                    "Bouton Réservation introuvable."
                )

            attendre(page, 2)

            date_element = trouver_date(
                page,
                date_cible
            )

            if not date_element:
                raise RuntimeError(
                    "Date introuvable."
                )

            ligne_midi = trouver_ligne_midi(page)

            if not ligne_midi:
                raise RuntimeError(
                    "Ligne Midi introuvable."
                )

            cellule = trouver_cellule(
                ligne_midi,
                date_element
            )

            if not cellule:
                raise RuntimeError(
                    "Cellule Midi/date introuvable."
                )

            if not cliquer_carre(cellule):
                raise RuntimeError(
                    "Impossible de sélectionner le repas."
                )

            attendre(page, 1)

            if not valider_reservation(page):
                raise RuntimeError(
                    "Impossible de valider la réservation."
                )

            actualiser(page)

            confirmation = verifier(page)

            return {
                "success": confirmation,
                "date": date_cible.strftime(
                    "%d/%m/%Y"
                ),
                "message": (
                    "Réservation effectuée."
                    if confirmation
                    else
                    "Validation effectuée, "
                    "mais confirmation non détectée."
                ),
            }

        finally:
            browser.close()


class handler(BaseHTTPRequestHandler):

    def envoyer(self, status, data):
        contenu = json.dumps(
            data,
            ensure_ascii=False
        ).encode("utf-8")

        self.send_response(status)

        self.send_header(
            "Content-Type",
            "application/json; charset=utf-8"
        )

        self.send_header(
            "Content-Length",
            str(len(contenu))
        )

        self.end_headers()

        self.wfile.write(contenu)

    def do_GET(self):
        try:
            resultat = executer()
            self.envoyer(200, resultat)

        except Exception as e:
            traceback.print_exc()

            self.envoyer(
                500,
                {
                    "success": False,
                    "error": str(e),
                }
            )

    def do_POST(self):
        self.do_GET()
