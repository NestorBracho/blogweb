In 2026, while working for the World Bank Group, I wrote `e3-django-dynamic-forms`, a dynamic form engine for Django. Today two or three internal projects at the bank use it, and it is published on [PyPI](https://pypi.org/project/e3-django-dynamic-forms/) under the MIT license with 210 automated tests.

It didn't start as a package. It started as one piece of a project, and when it became clear that several of the bank's projects needed exactly the same thing, the proposal was to put it on pip so each one could install it instead of copying it. This post covers what problem it solves, how it is designed and what was hardest.

## The problem: questionnaires that never stop changing

In field programs, questionnaires change all the time: a new question, an option that is no longer needed, a field that only makes sense if the previous answer was "yes". If every form is a hand-written `forms.Form`, each of those changes needs a developer, sometimes a migration, and always a deploy.

That has two costs. The program team is blocked waiting for development to change a question. And the codebase fills up with near-identical forms that someone has to maintain.

## The idea: the form is data

In `e3-django-dynamic-forms` a form isn't code, it is a JSON schema stored in the database. Staff design it in a visual builder, without touching code or deploying. The server turns that schema into real Django forms, with several pages, and stores each response as JSON.

A schema looks like this:

```json
{
    "pages": [
        {
            "title": "The facility",
            "fields": [
                {"name": "works", "type": "string", "label": "Does it work?", "required": true, "enum": ["Yes", "No"]},
                {
                    "name": "problem",
                    "type": "string",
                    "label": "What is wrong?",
                    "conditions": {"logic": "AND", "rules": [{"field": "works", "operator": "equals", "value": "No"}]}
                }
            ]
        }
    ]
}
```

The field types are few and concrete: text, number, integer, yes or no, date, file and geolocation. The last two are meant for field work: a photo as evidence and the coordinates of where the visit took place. A text field with a list of options becomes a dropdown, or checkboxes if it allows several. And any field can show or hide depending on earlier answers, even ones on another page.

## A strict schema on purpose

If the form is designed by someone who isn't a developer, the schema has to defend itself. That is why the validator is strict: it doesn't accept keys it doesn't know, field names must be unique across the whole form and each type only accepts its own validators. A `min_length` on a number field isn't silently ignored: it is an error shown to whoever wrote it.

It is less comfortable at first, but it prevents the worst case: a schema that saves fine, seems to work and fails weeks later, once someone has already collected data with it.

## One rule, two paths

Forms are filled in on the web, but responses also arrive through the REST API, for example from a mobile app. If each path validates in its own way, sooner or later they let different things through and the data stops being comparable.

The package has a single schema validator and a single response validator, and both the web forms and the API serializers use them. A response is checked for the same things wherever it comes from: that it has no fields the schema doesn't define, that the required ones are there, that each value has the right type and that options are within the allowed list.

## The hardest part: letting each project bring its own models

A package for a single project can decide what its models look like. One that several projects will install can't. Each of the bank's projects had its own needs: linking a form to its administrative unit, adding fields to the response, storing attachments its own way.

The solution was to use the same pattern Django uses for the user model: [swappable models](https://docs.djangoproject.com/en/5.2/topics/auth/customizing/#substituting-a-custom-user-model). The package provides abstract classes for the schema, the response and the attachment, and each project can declare in its settings that it wants to use its own version:

```python
# settings.py
DYNAMIC_FORMS_SCHEMA_MODEL = 'myapp.CustomFormSchema'
```

From the outside it looks like one line. Inside, it took quite a few changes:

- All of the package's code stopped importing the models directly and started asking for them through functions like `get_form_schema_model()`, so it gets whichever one the project configured.
- The `related_name` values stopped being fixed, because two models inheriting from the same abstract class would clash.
- The migrations had to declare that they depend on a model nobody knows until the project configures it, just like the ones that depend on `AUTH_USER_MODEL`.

And it produced a bug that only shows up once you publish a package. When Django resolves a swappable model, it sometimes hands foreign keys a reference object instead of the model's name, and code that expected a string failed. Version 0.3.1 fixes it, and also sets defaults for the three settings when the application starts, as Django does with `AUTH_USER_MODEL`. That way a project that doesn't want to customise anything doesn't have to configure anything.

The rest can also be changed from the settings: who counts as a field agent, how a user's administrative unit is found, which permissions protect each view or which base template is used. And the state of a multi-page form is kept in a pluggable backend: the session by default, but a project can store it in the cache or wherever it needs.

## Why a package and not copying the code

When several projects need the same thing, the temptation is to copy the folder. That works for a week. Then one project fixes a bug the others still have, another adds a field type its own way, and a few months later there are three versions that no longer look alike.

A package on pip forces the opposite: one numbered version, a changelog that says what changes and how to migrate, and tests that protect everyone who uses it. When a change breaks something, like renaming a `related_name`, the changelog says so and explains what to update.

## If it is useful to you

If your Django project needs forms that people who don't code can change, with serious validation and responses that also arrive through an API, you can install it:

```bash
pip install e3-django-dynamic-forms
```

The code is on [GitHub](https://github.com/e3tools/e3-django-dynamic-forms) and the full case is on [e3-django-dynamic-forms](/en/cases/e3-django-dynamic-forms/). If you have a [Django backend](/en/services/django-backend/) with a similar problem, [let's talk](/en/contact/).
