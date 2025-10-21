import discord
from discord import app_commands
from PIL import Image
import io
import os
from dotenv import load_dotenv  # <-- new line

# === CONFIGURATION ===
load_dotenv()  # <-- loads your token from .env file
TOKEN = os.getenv("TOKEN")  # <-- no more hardcoded secrets
GUILD_ID = 1381092425077882940  # replace with your server ID
WATERMARK_PATH = "Watermark.png"
# ======================

class WatermarkBot(discord.Client):
    def __init__(self):
        super().__init__(intents=discord.Intents.default())
        self.tree = app_commands.CommandTree(self)

    async def on_ready(self):
        await self.tree.sync(guild=discord.Object(id=GUILD_ID))
        print(f"✅ Logged in as {self.user}. Slash commands synced.")

bot = WatermarkBot()

@bot.tree.command(
    name="watermark",
    description="Adds a diagonal watermark to your image.",
    guild=discord.Object(id=GUILD_ID)
)
@app_commands.describe(
    attachment="The image to watermark",
    opacity="Transparency (0–100, default = 65)"
)
async def watermark(interaction: discord.Interaction, attachment: discord.Attachment, opacity: int = 65):
    await interaction.response.defer(thinking=True)

    if not attachment.content_type or not attachment.content_type.startswith("image/"):
        await interaction.followup.send("⚠️ Please upload a valid image file.")
        return

    if opacity < 0 or opacity > 100:
        await interaction.followup.send("⚠️ Opacity must be between 0 and 100.")
        return

    image_bytes = await attachment.read()

    # Open uploaded image
    with Image.open(io.BytesIO(image_bytes)).convert("RGBA") as base:
        base_w, base_h = base.size

        # Open watermark image
        with Image.open(WATERMARK_PATH).convert("RGBA") as watermark:
            wm_w, wm_h = watermark.size

            # Resize watermark to ~1/6 of base width
            target_w = int(base_w * 0.17)
            scale_ratio = target_w / wm_w
            target_h = int(wm_h * scale_ratio)
            watermark = watermark.resize((target_w, target_h))

            # Set watermark opacity (user-defined)
            alpha = watermark.split()[3]
            alpha = alpha.point(lambda p: p * (opacity / 100))
            watermark.putalpha(alpha)

            # Tile watermark layer
            tiled = Image.new("RGBA", (base_w * 2, base_h * 2), (0, 0, 0, 0))
            for y in range(0, base_h * 2, target_h + 10):
                for x in range(0, base_w * 2, target_w + 10):
                    tiled.paste(watermark, (x, y), watermark)

            # Rotate watermark layer (diagonal)
            rotated = tiled.rotate(30, expand=True)

            # Crop back to match image size
            x_center = (rotated.width - base_w) // 2
            y_center = (rotated.height - base_h) // 2
            rotated = rotated.crop((x_center, y_center, x_center + base_w, y_center + base_h))

            # Combine watermark and base
            watermarked = Image.alpha_composite(base, rotated)

            # Save to memory buffer
            output_buffer = io.BytesIO()
            watermarked.save(output_buffer, format="PNG")
            output_buffer.seek(0)

            # Send as reply
            await interaction.followup.send(
                f"*{interaction.user.mention}, your image is ready!*",
                file=discord.File(fp=output_buffer, filename="watermarked.png")
            )

bot.run(TOKEN)
