from django.contrib import messages
from django.db import IntegrityError, transaction
from django.db.models import Prefetch
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_http_methods

from songs.music import NOTE_INDEX, shift_note, transpose_chart
from songs.views import chord_diagrams_for, member_required
from .forms import AddSongForm, SetlistForm, SetlistSongForm
from .models import Setlist, SetlistSong, StageSession


def _owned_setlist(request, pk):
    return get_object_or_404(Setlist, pk=pk, owner=request.user)


@member_required
@require_http_methods(['GET'])
def setlist_list(request):
    entries = SetlistSong.objects.select_related('song').order_by('position')
    setlists = Setlist.objects.filter(owner=request.user).prefetch_related(Prefetch('entries', queryset=entries))
    return render(request, 'setlists/list.html', {'setlists': setlists})


@member_required
@require_http_methods(['GET', 'POST'])
def setlist_create(request):
    form = SetlistForm(request.POST if request.method == 'POST' else None)
    form.instance.owner = request.user
    if request.method == 'POST' and form.is_valid():
        try:
            with transaction.atomic():
                setlist = form.save()
        except IntegrityError:
            form.add_error('name', 'You already have a setlist with this name.')
        else:
            messages.success(request, 'Setlist created.')
            return redirect(setlist)
    return render(request, 'setlists/form.html', {'form': form})


@member_required
@require_http_methods(['GET'])
def setlist_detail(request, pk):
    setlist = _owned_setlist(request, pk)
    entries = list(setlist.entries.select_related('song'))
    add_form = AddSongForm(owner=request.user, setlist=setlist)
    return render(request, 'setlists/detail.html', {'setlist': setlist, 'entries': entries, 'add_form': add_form})


@member_required
@require_http_methods(['GET', 'POST'])
def setlist_edit(request, pk):
    setlist = _owned_setlist(request, pk)
    form = SetlistForm(request.POST if request.method == 'POST' else None, instance=setlist)
    if request.method == 'POST' and form.is_valid():
        try:
            with transaction.atomic():
                form.save()
        except IntegrityError:
            form.add_error('name', 'You already have a setlist with this name.')
        else:
            messages.success(request, 'Setlist updated.')
            return redirect(setlist)
    return render(request, 'setlists/form.html', {'form': form, 'setlist': setlist})


@member_required
@require_http_methods(['GET', 'POST'])
def setlist_delete(request, pk):
    setlist = _owned_setlist(request, pk)
    if request.method == 'POST':
        setlist.delete()
        messages.success(request, 'Setlist deleted.')
        return redirect('setlists:list')
    return render(request, 'setlists/delete.html', {'setlist': setlist})


@member_required
@require_http_methods(['POST'])
def add_song(request, pk):
    setlist = _owned_setlist(request, pk)
    form = AddSongForm(request.POST, owner=request.user, setlist=setlist)
    if form.is_valid():
        with transaction.atomic():
            setlist = Setlist.objects.select_for_update().get(pk=setlist.pk)
            count = setlist.entries.count()
            if count >= 50:
                form.add_error(None, 'A setlist can hold up to 50 songs.')
            else:
                try:
                    with transaction.atomic():
                        SetlistSong.objects.create(setlist=setlist, song=form.cleaned_data['song'], position=count + 1)
                except IntegrityError:
                    form.add_error(None, 'That song is already in this setlist. Refresh and try again.')
                else:
                    setlist.save(update_fields=['updated_at'])
                    messages.success(request, 'Song added to setlist.')
                    return redirect(setlist)
    entries = list(setlist.entries.select_related('song'))
    return render(request, 'setlists/detail.html', {'setlist': setlist, 'entries': entries, 'add_form': form}, status=400)


@member_required
@require_http_methods(['GET', 'POST'])
def entry_edit(request, pk, entry_pk):
    setlist = _owned_setlist(request, pk)
    entry = get_object_or_404(SetlistSong, pk=entry_pk, setlist=setlist)
    form = SetlistSongForm(request.POST if request.method == 'POST' else None, instance=entry)
    if request.method == 'POST' and form.is_valid():
        form.save()
        messages.success(request, 'Setlist song settings saved.')
        return redirect(setlist)
    return render(request, 'setlists/entry_form.html', {'setlist': setlist, 'entry': entry, 'form': form})


@member_required
@require_http_methods(['POST'])
def entry_remove(request, pk, entry_pk):
    setlist = _owned_setlist(request, pk)
    with transaction.atomic():
        setlist = Setlist.objects.select_for_update().get(pk=setlist.pk)
        entry = get_object_or_404(SetlistSong, pk=entry_pk, setlist=setlist)
        entry.delete()
        setlist.save(update_fields=['updated_at'])
    messages.success(request, 'Song removed from setlist.')
    return redirect(setlist)


@member_required
@require_http_methods(['POST'])
def entry_move(request, pk, entry_pk):
    setlist = _owned_setlist(request, pk)
    direction = request.POST.get('direction')
    if direction not in {'up', 'down'}:
        return redirect(setlist)
    with transaction.atomic():
        setlist = Setlist.objects.select_for_update().get(pk=setlist.pk)
        entry = get_object_or_404(SetlistSong, pk=entry_pk, setlist=setlist)
        target_position = entry.position + (-1 if direction == 'up' else 1)
        other = setlist.entries.filter(position=target_position).first()
        if other:
            entry.position = 51
            entry.save(update_fields=['position'])
            other.position = target_position + (1 if direction == 'up' else -1)
            other.save(update_fields=['position'])
            entry.position = target_position
            entry.save(update_fields=['position'])
            setlist.save(update_fields=['updated_at'])
    return redirect(setlist)


def _current_stage(request, setlist):
    return StageSession.objects.filter(owner=request.user, setlist=setlist, status=StageSession.Status.ACTIVE, login_session_key=request.session.session_key).first()


@member_required
@require_http_methods(['POST'])
def stage_start(request, pk):
    setlist = _owned_setlist(request, pk)
    if not setlist.entries.exists():
        messages.error(request, 'Add a song before starting Stage View.')
        return redirect(setlist)
    if not request.session.session_key:
        request.session.save()
    with transaction.atomic():
        StageSession.objects.filter(owner=request.user, status=StageSession.Status.ACTIVE).update(status=StageSession.Status.ENDED, ended_at=timezone.now())
        StageSession.objects.create(owner=request.user, setlist=setlist, login_session_key=request.session.session_key)
    return redirect('setlists:stage', pk=setlist.pk)


@member_required
@require_http_methods(['GET'])
def stage(request, pk):
    setlist = _owned_setlist(request, pk)
    active = _current_stage(request, setlist)
    if not active:
        messages.error(request, 'Start Stage View from your setlist.')
        return redirect(setlist)
    entries = list(setlist.entries.select_related('song'))
    if not entries:
        active.status = StageSession.Status.ENDED
        active.ended_at = timezone.now()
        active.save(update_fields=['status', 'ended_at'])
        return redirect(setlist)
    position = max(1, min(active.current_position, len(entries)))
    if position != active.current_position:
        active.current_position = position
        active.save(update_fields=['current_position'])
    entry = entries[position - 1]
    song = entry.song
    key = entry.key_override or song.original_key
    offset = NOTE_INDEX[key] - NOTE_INDEX[song.original_key]
    bpm = entry.bpm_override or song.tempo_bpm or request.user.default_bpm
    return render(request, 'setlists/stage.html', {
        'setlist': setlist, 'entry': entry, 'position': position, 'total': len(entries),
        'chart_blocks': transpose_chart(song.content, offset, entry.capo_override or 0, request.user.preferred_accidentals),
        'sounding_key': shift_note(song.original_key, offset, request.user.preferred_accidentals), 'scroll_bpm': bpm,
        'diagrams': chord_diagrams_for(request.user),
        'autoplay': request.GET.get('autoplay') == '1',
    })


@member_required
@require_http_methods(['POST'])
def stage_navigate(request, pk):
    setlist = _owned_setlist(request, pk)
    active = _current_stage(request, setlist)
    if not active:
        return redirect(setlist)
    direction = request.POST.get('direction')
    delta = -1 if direction == 'previous' else 1 if direction == 'next' else 0
    active.current_position = max(1, min(active.current_position + delta, setlist.entries.count()))
    active.save(update_fields=['current_position'])
    stage_url = reverse('setlists:stage', kwargs={'pk': setlist.pk})
    if request.POST.get('autoplay') == '1':
        return redirect(f'{stage_url}?autoplay=1')
    return redirect(stage_url)


@member_required
@require_http_methods(['POST'])
def stage_end(request, pk):
    setlist = _owned_setlist(request, pk)
    active = _current_stage(request, setlist)
    if active:
        active.status = StageSession.Status.ENDED
        active.ended_at = timezone.now()
        active.save(update_fields=['status', 'ended_at'])
    return redirect(setlist)

# Create your views here.
