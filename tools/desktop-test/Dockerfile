FROM goldcage-fastbuild-dev:check
WORKDIR /test
COPY ssh.py git_center.py resources.py toolchains.py ai.py glass.sh glass.py dropdowns.py worktrees.py studio3.py services.py projects.py doctor.py isolate.sh smoke.sh settings.py tools/desktop-test/
RUN mkdir -p desktop/root && ln -s /usr desktop/root/usr && \
    sed -i 's/\r$//' tools/desktop-test/*.sh
USER abc
