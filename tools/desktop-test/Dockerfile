FROM goldcage-fastbuild-dev:check
WORKDIR /test
COPY projects.py doctor.py isolate.sh smoke.sh settings.py tools/desktop-test/
RUN mkdir -p desktop/root && ln -s /usr desktop/root/usr && \
    sed -i 's/\r$//' tools/desktop-test/*.sh
USER abc
