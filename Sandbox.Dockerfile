FROM mcr.microsoft.com/powershell:7.4-ubuntu-22.04
RUN apt-get update && apt-get install -y --no-install-recommends python3 python3-yaml && rm -rf /var/lib/apt/lists/*
COPY sandbox.py /opt/sandbox.py
USER 1000:1000
WORKDIR /workspace
ENTRYPOINT ["python3","/opt/sandbox.py"]
