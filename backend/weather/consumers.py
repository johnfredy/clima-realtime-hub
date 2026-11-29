import json

from channels.generic.websocket import AsyncWebsocketConsumer

from .services import WEATHER_UPDATES_GROUP


class WeatherConsumer(AsyncWebsocketConsumer):
    async def connect(self):
        await self.channel_layer.group_add(WEATHER_UPDATES_GROUP, self.channel_name)
        await self.accept()

    async def disconnect(self, close_code):
        await self.channel_layer.group_discard(WEATHER_UPDATES_GROUP, self.channel_name)

    async def weather_created(self, event):
        await self.send(
            text_data=json.dumps(
                {
                    "event": "weather.created",
                    "data": event["data"],
                }
            )
        )