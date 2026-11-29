FROM ubuntu:22.04

ENV DEBIAN_FRONTEND=noninteractive

RUN apt-get update && apt-get install -y \
    python3 python3-pip \
    git cmake libssl-dev libminizip-dev \
    && git clone https://github.com/zhlynn/zsign /tmp/zsign \
    && cd /tmp/zsign && cmake . && make && cp zsign /usr/local/bin/ \
    && rm -rf /tmp/zsign \
    && apt-get clean

WORKDIR /app
COPY requirements.txt .
RUN pip3 install -r requirements.txt

COPY . .
RUN mkdir -p uploads signed certs

EXPOSE 5000
CMD ["python3", "app.py"]
