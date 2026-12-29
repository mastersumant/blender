# Setup on a new computer

1. Install [Git](https://git-scm.com/downloads) and [Blender](https://www.blender.org/download/) 5.3 or newer.
2. Tell Git who you are (once):

       git config --global user.name "Your Name"
       git config --global user.email "you@example.com"

3. Get the project:

       git clone https://github.com/mastersumant/blender.git

4. Open `projects/car_video/full/00_full_video.blend`, click the **Layout** tab and press Space over the 3D view.

## Making a change

    git pull
    git switch -c my-change
    # edit and save in Blender
    git add -A
    git commit -m "Say what you changed"
    git push -u origin my-change

Git can't merge .blend files. Edit a file on one computer at a time: push when you finish, pull before you start.
