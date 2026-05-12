FROM golang:1.24-alpine AS builder

WORKDIR /src

COPY go.mod go.sum ./
RUN go mod download

COPY . .
RUN CGO_ENABLED=0 GOOS=linux go build -o /bin/media-service ./cmd

FROM alpine:3.21

WORKDIR /app
COPY --from=builder /bin/media-service /app/media-service

EXPOSE 4200 50059

CMD ["/app/media-service"]
