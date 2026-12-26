from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db.models import Count
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse_lazy
from django.utils.timezone import now
from django.views.generic import CreateView

from core.constants import POSTS_BY_PAGE
from .forms import CommentForm, PostForm, ProfileForm, RegistrationForm
from .models import Category, Comment, Post

User = get_user_model()


def visible_posts(queryset):
    return queryset.filter(
        is_published=True,
        pub_date__lte=now(),
        category__is_published=True,
    )


def prepared_posts(queryset):
    return queryset.select_related(
        'author', 'category', 'location'
    ).annotate(comment_count=Count('comments')).order_by(*Post._meta.ordering)


def paginated(request, queryset):
    return Paginator(queryset, POSTS_BY_PAGE).get_page(request.GET.get('page'))


def index(request):
    posts = prepared_posts(visible_posts(Post.objects.all()))
    return render(request, 'blog/index.html', {
        'page_obj': paginated(request, posts)
    })


def category_posts(request, category_slug):
    category = get_object_or_404(
        Category, slug=category_slug, is_published=True
    )
    posts = prepared_posts(visible_posts(category.posts.all()))
    return render(request, 'blog/category.html', {
        'category': category, 'page_obj': paginated(request, posts)
    })


def profile(request, username):
    profile_user = get_object_or_404(User, username=username)
    posts = Post.objects.filter(author=profile_user)
    if request.user != profile_user:
        posts = visible_posts(posts)
    return render(request, 'blog/profile.html', {
        'profile': profile_user,
        'page_obj': paginated(request, prepared_posts(posts)),
    })


def post_detail(request, post_id):
    post = get_object_or_404(prepared_posts(Post.objects.all()), pk=post_id)
    if request.user != post.author and (
        not post.is_published or post.pub_date > now()
        or post.category is None or not post.category.is_published
    ):
        raise Http404
    return render(request, 'blog/detail.html', {
        'post': post,
        'comments': post.comments.select_related('author').all(),
        'form': CommentForm(),
    })


class RegistrationView(CreateView):
    form_class = RegistrationForm
    template_name = 'registration/registration_form.html'
    success_url = reverse_lazy('login')


@login_required
def edit_profile(request):
    form = ProfileForm(request.POST or None, instance=request.user)
    if request.method == 'POST' and form.is_valid():
        form.save()
        return redirect('blog:profile', username=request.user.username)
    return render(request, 'blog/user.html', {'form': form})


@login_required
def create_post(request):
    form = PostForm(request.POST or None, request.FILES or None)
    if request.method == 'POST' and form.is_valid():
        post = form.save(commit=False)
        post.author = request.user
        post.save()
        return redirect('blog:profile', username=request.user.username)
    return render(request, 'blog/create.html', {'form': form})


@login_required
def edit_post(request, post_id):
    post = get_object_or_404(Post, pk=post_id)
    if request.user != post.author:
        return redirect('blog:post_detail', post_id=post_id)
    form = PostForm(request.POST or None, request.FILES or None, instance=post)
    if request.method == 'POST' and form.is_valid():
        form.save()
        return redirect('blog:post_detail', post_id=post_id)
    return render(request, 'blog/create.html', {'form': form})


@login_required
def delete_post(request, post_id):
    post = get_object_or_404(Post, pk=post_id)
    if request.user != post.author:
        return redirect('blog:post_detail', post_id=post_id)
    if request.method == 'POST':
        post.delete()
        return redirect('blog:profile', username=request.user.username)
    return render(request, 'blog/create.html', {
        'form': PostForm(instance=post)
    })


@login_required
def add_comment(request, post_id):
    post = get_object_or_404(visible_posts(Post.objects.all()), pk=post_id)
    form = CommentForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        comment = form.save(commit=False)
        comment.author = request.user
        comment.post = post
        comment.save()
    return redirect('blog:post_detail', post_id=post_id)


@login_required
def edit_comment(request, post_id, comment_id):
    comment = get_object_or_404(Comment, pk=comment_id, post_id=post_id)
    if request.user != comment.author:
        return redirect('blog:post_detail', post_id=post_id)
    form = CommentForm(request.POST or None, instance=comment)
    if request.method == 'POST' and form.is_valid():
        form.save()
        return redirect('blog:post_detail', post_id=post_id)
    return render(request, 'blog/comment.html', {
        'comment': comment, 'form': form
    })


@login_required
def delete_comment(request, post_id, comment_id):
    comment = get_object_or_404(Comment, pk=comment_id, post_id=post_id)
    if request.user != comment.author:
        return redirect('blog:post_detail', post_id=post_id)
    if request.method == 'POST':
        comment.delete()
        return redirect('blog:post_detail', post_id=post_id)
    return render(request, 'blog/comment.html', {
        'comment': comment
    })
