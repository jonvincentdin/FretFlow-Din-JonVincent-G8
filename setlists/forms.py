from django import forms

from songs.models import Song
from .models import Setlist, SetlistSong


class SetlistForm(forms.ModelForm):
    class Meta:
        model = Setlist
        fields = ('name', 'description', 'event_date')
        widgets = {'event_date': forms.DateInput(attrs={'type': 'date'})}

    def clean_name(self):
        name = self.cleaned_data['name'].strip()
        if self.instance.owner_id and Setlist.objects.filter(owner_id=self.instance.owner_id, name__iexact=name).exclude(pk=self.instance.pk).exists():
            raise forms.ValidationError('You already have a setlist with this name.')
        return name


class AddSongForm(forms.Form):
    song = forms.ModelChoiceField(queryset=Song.objects.none(), empty_label='Choose a song')

    def __init__(self, *args, owner, setlist, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['song'].queryset = Song.objects.filter(owner=owner).exclude(content='').exclude(setlist_entries__setlist=setlist).order_by('title')


class SetlistSongForm(forms.ModelForm):
    class Meta:
        model = SetlistSong
        fields = ('key_override', 'capo_override', 'bpm_override')
        labels = {'key_override': 'Key override (optional)', 'capo_override': 'Capo fret (optional)', 'bpm_override': 'Tempo BPM (optional)'}
        widgets = {'capo_override': forms.NumberInput(attrs={'min': 0, 'max': 12}), 'bpm_override': forms.NumberInput(attrs={'min': 40, 'max': 240})}
