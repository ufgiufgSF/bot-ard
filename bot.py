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


def cliquer_valider(page):
    log("Recherche du bouton Valider...")

    candidats = [
        page.get_by_role("button", name="Valider", exact=True),
        page.get_by_role("link", name="Valider", exact=True),
        page.locator("input[type='submit']"),
        page.locator("button"),
    ]

    for candidat in candidats:
        try:
            if candidat.count() == 0:
                continue

            for i in range(candidat.count()):
                element = candidat.nth(i)

                if not element.is_visible():
                    continue

                texte = normaliser(
                    element.inner_text(timeout=1000)
                    if element.evaluate("(e) => e.tagName") != "INPUT"
                    else element.get_attribute("value") or ""
                )

                if texte == "valider":
                    element.click()
                    log("Bouton Valider cliqué.")
                    return True

        except Exception:
            continue

    return False


def ouvrir_reservation(page):
    log("Recherche de la rubrique Réservation...")

    candidats = [
        page.get_by_text("Réservation", exact=True),
        page.get_by_text("Reservation", exact=True),
        page.locator("a"),
        page.locator("button"),
    ]

    for candidat in candidats:
        try:
            for i in range(candidat.count()):
                element = candidat.nth(i)

                if not element.is_visible():
                    continue

                texte = normaliser(element.inner_text())

                if texte in ("réservation", "reservation"):
                    element.click()
                    attendre(page, 2)
                    log("Rubrique Réservation ouverte.")
                    return True

        except Exception:
            continue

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

    textes = [
        f"{jour:02d}/{mois:02d}/{annee}",
        f"{jour}/{mois}/{annee}",
        f"{jour:02d}/{mois:02d}",
        f"{jour}/{mois}",
        f"{jour} {mois_fr[mois]} {annee}",
        f"{jour} {mois_fr[mois]}",
    ]

    for texte_recherche in textes:
        cible = normaliser(texte_recherche)

        elements = page.locator("td, th, div, span")

        try:
            for i in range(elements.count()):
                element = elements.nth(i)

                if not element.is_visible():
                    continue

                texte = normaliser(element.inner_text())

                if texte == cible:
                    log(f"Date trouvée : {texte_recherche}")
                    return element

        except Exception:
            continue

    # Dernier recours : rechercher uniquement le numéro du jour
    elements = page.locator("td, th")

    try:
        for i in range(elements.count()):
            element = elements.nth(i)

            if not element.is_visible():
                continue

            texte = normaliser(element.inner_text())

            if texte == str(jour):
                log(f"Jour trouvé par numéro : {jour}")
                return element

    except Exception:
        pass

    return None


def trouver_ligne_midi(page):
    log("Recherche de la ligne Midi...")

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

    # On récupère la colonne de la date dans le tableau.
    try:
        cellule_date = date_element.locator("xpath=ancestor::td[1]")

        if cellule_date.count() == 0:
            cellule_date = date_element.locator("xpath=ancestor::th[1]")

        if cellule_date.count() > 0:
            index = cellule_date.evaluate(
                """
                el => {
                    const row = el.parentElement;
                    return Array.from(row.children).indexOf(el);
                }
                """
            )

            cellules = ligne_midi.locator("td, th")

            if index >= 0 and index < cellules.count():
                return cellules.nth(index)

    except Exception:
        pass

    return None


def trouver_carre_gris(cellule):
    if not cellule:
        return None

    # Première méthode : checkbox HTML.
    try:
        checkbox = cellule.locator(
            "input[type='checkbox'], input[type='radio']"
        )

        for i in range(checkbox.count()):
            element = checkbox.nth(i)

            if element.is_visible():
                return element

    except Exception:
        pass

    # Deuxième méthode : éléments cliquables.
    selecteurs = [
        "button",
        "[role='checkbox']",
        "[role='radio']",
        "[role='button']",
        "label",
        "span",
        "div",
        "a",
    ]

    for selecteur in selecteurs:
        try:
            elements = cellule.locator(selecteur)

            for i in range(elements.count()):
                element = elements.nth(i)

                if not element.is_visible():
                    continue

                box = element.bounding_box()

                if not box:
                    continue

                largeur = box["width"]
                hauteur = box["height"]

                # Petit élément carré correspondant au sélecteur.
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

    carre = trouver_carre_gris(cellule)

    if not carre:
        log("Carré de sélection introuvable.")
        return False

    try:
        carre.scroll_into_view_if_needed()
    except Exception:
        pass

    try:
        carre.click(force=True)
        log("Carré cliqué.")
        return True
    except Exception as e:
        log(f"Erreur lors du clic : {e}")

    return False


def cliquer_bouton_texte(page, texte_recherche):
    cible = normaliser(texte_recherche)

    elements = page.locator(
        "button, input[type='button'], input[type='submit'], a"
    )

    try:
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
        pass

    return False


def valider_reservation(page):
    log("Validation de la réservation...")

    # Première validation
    if not cliquer_bouton_texte(page, "VALIDER LA RÉSERVATION"):
        log("Première validation introuvable.")
        return False

    attendre(page, 1)

    # Deuxième validation dans la confirmation
    if not cliquer_bouton_texte(page, "VALIDER LA RÉSERVATION"):
        log("Deuxième validation introuvable.")
        return False

    attendre(page, 2)

    log("Réservation validée.")
    return True


def actualiser(page):
    log("Actualisation...")

    if cliquer_bouton_texte(page, "ACTUALISER"):
        attendre(page, 2)
        return True

    return False


def verifier_reservation(page):
    try:
        texte = normalise_page(page)

        if "demande en attente de traitement" in texte:
            log("Demande en attente de traitement détectée.")
            return True

    except Exception:
        pass

    return False


def normalise_page(page):
    try:
        return normaliser(page.locator("body").inner_text())
    except Exception:
        return ""


def calculer_date_reservation():
    maintenant = datetime.now()
    jour = maintenant.weekday()

    # Vendredi -> lundi
    if jour == 4:
        date_cible = maintenant + timedelta(days=3)

    # Samedi -> lundi
    elif jour == 5:
        date_cible = maintenant + timedelta(days=2)

    # Dimanche -> lundi
    elif jour == 6:
        date_cible = maintenant + timedelta(days=1)

    # Autres jours -> lendemain
    else:
        date_cible = maintenant + timedelta(days=1)

    return date_cible


def executer_reservation():
    if not IDENTIFIANT:
        raise RuntimeError("ARD_IDENTIFIANT est absent.")

    if not MOT_DE_PASSE:
        raise RuntimeError("ARD_MOT_DE_PASSE est absent.")

    date_cible = calculer_date_reservation()

    log(
        f"Date cible : "
        f"{date_cible.strftime('%d/%m/%Y')}"
    )

    if date_cible.weekday() not in JOURS_AUTORISES:
        log("Aucune réservation prévue pour cette journée.")
        return {
            "success": True,
            "message": "Aucune réservation nécessaire."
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
            log("Ouverture du site ARD...")
            page.goto(
                URL,
                wait_until="domcontentloaded",
                timeout=60000,
            )

            attendre(page, 2)

            # Identifiant
            inputs = page.locator("input")

            champ_identifiant = None
            champ_password = None

            for i in range(inputs.count()):
                element = inputs.nth(i)

                try:
                    type_input = (
                        element.get_attribute("type")
                        or "text"
                    ).lower()

                    if type_input == "password":
                        champ_password = element
                    elif not champ_identifiant and type_input in (
                        "text",
                        "email",
                    ):
                        champ_identifiant = element

                except Exception:
                    continue

            if not champ_identifiant:
                raise RuntimeError(
                    "Champ identifiant introuvable."
                )

            if not champ_password:
                raise RuntimeError(
                    "Champ mot de passe introuvable."
                )

            champ_identifiant.fill(IDENTIFIANT)
            champ_password.fill(MOT_DE_PASSE)

            log("Identifiants remplis.")

            if not cliquer_valider(page):
                raise RuntimeError(
                    "Bouton Valider introuvable."
                )

            page.wait_for_load_state(
                "domcontentloaded",
                timeout=30000,
            )

            attendre(page, 2)

            if not ouvrir_reservation(page):
                raise RuntimeError(
                    "Rubrique Réservation introuvable."
                )

            date_element = trouver_date(
                page,
                date_cible,
            )

            if not date_element:
                raise RuntimeError(
                    "Date de réservation introuvable."
                )

            ligne_midi = trouver_ligne_midi(page)

            if not ligne_midi:
                raise RuntimeError(
                    "Ligne Midi introuvable."
                )

            cellule = trouver_cellule(
                ligne_midi,
                date_element,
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

            reservee = verifier_reservation(page)

            return {
                "success": reservee,
                "date": date_cible.strftime("%d/%m/%Y"),
                "message": (
                    "Réservation effectuée."
                    if reservee
                    else
                    "Validation effectuée mais confirmation "
                    "non détectée."
                ),
            }

        finally:
            browser.close()


class handler(BaseHTTPRequestHandler):

    def do_GET(self):
        try:
            resultat = executer_reservation()

            contenu = json.dumps(
                resultat,
                ensure_ascii=False
            ).encode("utf-8")

            self.send_response(200)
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

        except Exception as e:
            log("ERREUR :")
            traceback.print_exc()

            contenu = json.dumps(
                {
                    "success": False,
                    "error": str(e),
                },
                ensure_ascii=False
            ).encode("utf-8")

            self.send_response(500)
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

    def do_POST(self):
        self.do_GET()
