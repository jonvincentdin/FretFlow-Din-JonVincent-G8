import re

from django.core.exceptions import ValidationError
from django.utils.translation import gettext as _


class LetterAndDigitPasswordValidator:
    def validate(self, password, user=None):
        if not re.search(r'[A-Za-z]', password) or not re.search(r'\d', password):
            raise ValidationError(_('Your password must contain at least one letter and one digit.'), code='password_letters_digits')

    def get_help_text(self):
        return _('Your password must contain at least one letter and one digit.')
