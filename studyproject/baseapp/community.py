from django.contrib.auth.decorators import login_required
from django.http import HttpResponseForbidden
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse

from .forms import ClassForm, ListingForm, ShareForm, TeammateForm
from .models import ClassSession, Listing, ListingPhoto, Room, Share, TeammateCall


def _can_post(user, room):
    if not user.is_authenticated:
        return False
    if room.host_id == user.id:
        return True
    return room.participants.filter(pk=user.id).exists()


@login_required
def class_create(request, pk):
    room = get_object_or_404(Room, id=pk)
    if not _can_post(request.user, room):
        return HttpResponseForbidden('Join the room before hosting a class')

    form = ClassForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        data = form.cleaned_data
        session = ClassSession.objects.create(
            room=room,
            host=request.user,
            title=data['title'].strip(),
            starts_at=data['starts_at'],
            kind=data['kind'],
            meeting_link=data['meeting_link'] or '',
            content=data['content'] or '',
        )
        room.participants.add(request.user)
        room.touch()
        if session.kind == ClassSession.TUTOR:
            return redirect('tutor-class', pk=room.id, class_id=session.id)
        return redirect('room', pk=room.id)

    return render(request, 'baseapp/class_form.html', {'form': form, 'room': room})


@login_required
def share_create(request, pk):
    room = get_object_or_404(Room, id=pk)
    if not _can_post(request.user, room):
        return HttpResponseForbidden('Join the room before sharing a file')

    form = ShareForm(request.POST or None, request.FILES or None)
    if request.method == 'POST' and form.is_valid():
        data = form.cleaned_data
        Share.objects.create(
            room=room,
            user=request.user,
            kind=data['kind'],
            title=data['title'].strip(),
            description=data['description'] or '',
            link=data['link'] or '',
            file=data['file'],
        )
        room.participants.add(request.user)
        room.touch()
        return redirect('room', pk=room.id)

    return render(request, 'baseapp/share_form.html', {'form': form, 'room': room})


def teammates(request):
    calls = TeammateCall.objects.select_related('user')
    return render(request, 'baseapp/teammates.html', {'calls': calls})


@login_required
def teammate_create(request):
    initial = None
    if request.method != 'POST':
        initial = {'course': request.user.course, 'school': request.user.school}
    form = TeammateForm(request.POST or None, initial=initial)
    if request.method == 'POST' and form.is_valid():
        data = form.cleaned_data
        TeammateCall.objects.create(
            user=request.user,
            title=data['title'].strip(),
            course=data['course'].strip(),
            school=data['school'].strip(),
            detail=data['detail'].strip(),
        )
        return redirect('teammates')
    return render(request, 'baseapp/teammate_form.html', {'form': form})


@login_required
def teammate_delete(request, pk):
    call = get_object_or_404(TeammateCall, id=pk)
    if request.user != call.user:
        return HttpResponseForbidden('Only the author can delete this post')
    if request.method == 'POST':
        call.delete()
        return redirect('teammates')
    return render(request, 'baseapp/delete.html', {'obj': call, 'back': reverse('teammates')})


def market(request):
    listings = Listing.objects.select_related('seller').prefetch_related('photos')
    return render(request, 'baseapp/market.html', {'listings': listings})


def listing_detail(request, pk):
    listing = get_object_or_404(
        Listing.objects.select_related('seller').prefetch_related('photos'),
        id=pk,
    )
    return render(request, 'baseapp/listing_detail.html', {'listing': listing})


def _save_photos(listing, uploads):
    saved = 0
    for upload in uploads:
        if saved >= 6:
            break
        if not upload:
            continue
        ListingPhoto.objects.create(listing=listing, image=upload)
        saved += 1


@login_required
def listing_create(request):
    form = ListingForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        data = form.cleaned_data
        listing = Listing.objects.create(
            seller=request.user,
            title=data['title'].strip(),
            description=data['description'] or '',
            price=data['price'],
            condition=data['condition'],
            contact=data['contact'].strip(),
        )
        _save_photos(listing, request.FILES.getlist('photos'))
        return redirect('listing', pk=listing.id)
    return render(request, 'baseapp/listing_form.html', {'form': form})


@login_required
def listing_edit(request, pk):
    listing = get_object_or_404(Listing, id=pk)
    if request.user != listing.seller:
        return HttpResponseForbidden('Only the seller can edit this listing')
    initial = {
        'title': listing.title,
        'price': listing.price,
        'condition': listing.condition,
        'description': listing.description,
        'contact': listing.contact,
    }
    form = ListingForm(request.POST or None, initial=None if request.method == 'POST' else initial)
    if request.method == 'POST' and form.is_valid():
        data = form.cleaned_data
        listing.title = data['title'].strip()
        listing.price = data['price']
        listing.condition = data['condition']
        listing.description = data['description'] or ''
        listing.contact = data['contact'].strip()
        listing.save()
        _save_photos(listing, request.FILES.getlist('photos'))
        return redirect('listing', pk=listing.id)
    return render(request, 'baseapp/listing_form.html', {'form': form, 'listing': listing})


@login_required
def listing_delete(request, pk):
    listing = get_object_or_404(Listing, id=pk)
    if request.user != listing.seller:
        return HttpResponseForbidden('Only the seller can delete this listing')
    if request.method == 'POST':
        listing.delete()
        return redirect('market')
    return render(
        request,
        'baseapp/delete.html',
        {'obj': listing, 'back': reverse('listing', args=[listing.id])},
    )
