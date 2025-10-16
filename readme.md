# Wagtail menu example

How to see for yourself:

1. `git clone https://github.com/Nigel2392/wagtail-menus-example.git`

2. `cd wagtail-menus-example`

3. `python -m venv ./.venv`

4. `source .venv/bin/activate` (Linux/Mac) or `.venv\Scripts\activate` (Windows)

5. `pip install -r requirements.txt`

6. `python manage.py migrate`

7. `python manage.py createsuperuser`

8. `python manage.py runserver`

9. Navigate to the wagtail admin interface at `http://<ADDR:PORT>/admin` and log in with the superuser account you created.

10. Create a root menu object in the settings section.
    It is possible to already add menu items here, these are provided as an InlinePanel in the menu model.

11. Go to the snippets section and see the formatting of the menu items.
