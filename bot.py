import discord
from discord.ext import commands, tasks
from discord import app_commands
import sqlite3
import random
import asyncio
import datetime
import os
from typing import Optional

# ============================================================
# ตั้งค่า Bot
# ============================================================
TOKEN = os.getenv("DISCORD_TOKEN", "MTUwOTc5MTcxNTkyMDQ0OTY0OA.GfTKk4.n8lTz1tOjJ2RPyUCuYA81-ypLi5m5oxJW02LKA")
OWNER_USERNAME = "fakeelle.09"

INTENTS = discord.Intents.all()
bot = commands.Bot(command_prefix="!", intents=INTENTS, help_command=None)
tree = bot.tree

# ============================================================
# ฐานข้อมูล SQLite
# ============================================================
DB_FILE = "game.db"

def init_db():
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()

    # ตารางผู้ใช้
    c.execute("""
        CREATE TABLE IF NOT EXISTS users (
            user_id INTEGER PRIMARY KEY,
            guild_id INTEGER,
            cash INTEGER DEFAULT 0,
            bank INTEGER DEFAULT 0,
            exp INTEGER DEFAULT 0,
            level INTEGER DEFAULT 1,
            hp INTEGER DEFAULT 100,
            max_hp INTEGER DEFAULT 100,
            damage INTEGER DEFAULT 10,
            drop_rate REAL DEFAULT 1.0,
            sell_bonus REAL DEFAULT 1.0,
            job TEXT DEFAULT NULL,
            job_level INTEGER DEFAULT 1,
            nickname TEXT DEFAULT NULL,
            last_job REAL DEFAULT 0,
            last_pig REAL DEFAULT 0,
            last_lottery REAL DEFAULT 0
        )
    """)

    # ตารางกระเป๋า (inventory)
    c.execute("""
        CREATE TABLE IF NOT EXISTS inventory (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            item_name TEXT,
            quantity INTEGER DEFAULT 1,
            item_type TEXT DEFAULT 'normal'
        )
    """)

    # ตารางไอเทม (admin สร้าง)
    c.execute("""
        CREATE TABLE IF NOT EXISTS items (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT UNIQUE,
            item_type TEXT,
            price INTEGER,
            damage INTEGER DEFAULT 0,
            description TEXT DEFAULT ''
        )
    """)

    # ตลาดซื้อขาย
    c.execute("""
        CREATE TABLE IF NOT EXISTS market (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            seller_id INTEGER,
            item_name TEXT,
            quantity INTEGER,
            price_each INTEGER,
            listed_at REAL DEFAULT 0
        )
    """)

    # ลอตเตอรี่
    c.execute("""
        CREATE TABLE IF NOT EXISTS lottery (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            ticket_number TEXT,
            bought_at REAL DEFAULT 0
        )
    """)

    # ผลรางวัลลอตเตอรี่
    c.execute("""
        CREATE TABLE IF NOT EXISTS lottery_result (
            id INTEGER PRIMARY KEY CHECK (id = 1),
            draw_time REAL DEFAULT 0,
            numbers TEXT DEFAULT ''
        )
    """)
    c.execute("INSERT OR IGNORE INTO lottery_result (id) VALUES (1)")

    # บอส
    c.execute("""
        CREATE TABLE IF NOT EXISTS boss (
            id INTEGER PRIMARY KEY CHECK (id = 1),
            name TEXT DEFAULT 'บอสใหญ่',
            hp INTEGER DEFAULT 0,
            max_hp INTEGER DEFAULT 0,
            is_active INTEGER DEFAULT 0,
            drop_items TEXT DEFAULT ''
        )
    """)
    c.execute("INSERT OR IGNORE INTO boss (id) VALUES (1)")

    # ฉายา
    c.execute("""
        CREATE TABLE IF NOT EXISTS titles (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT UNIQUE,
            bonus_hp INTEGER DEFAULT 0,
            bonus_exp REAL DEFAULT 1.0,
            bonus_damage INTEGER DEFAULT 0,
            bonus_drop REAL DEFAULT 1.0,
            bonus_sell REAL DEFAULT 1.0
        )
    """)

    # ฉายาของผู้เล่น
    c.execute("""
        CREATE TABLE IF NOT EXISTS user_titles (
            user_id INTEGER,
            title_name TEXT,
            PRIMARY KEY (user_id, title_name)
        )
    """)

    # สิ่งของที่รอแปรรูป
    c.execute("""
        CREATE TABLE IF NOT EXISTS processing (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            item_name TEXT,
            quantity INTEGER,
            done_at REAL
        )
    """)

    # การตั้งค่าป้องกันเซิร์ฟเวอร์
    c.execute("""
        CREATE TABLE IF NOT EXISTS guild_protection (
            guild_id INTEGER PRIMARY KEY,
            enabled INTEGER DEFAULT 0,
            no_create_channel INTEGER DEFAULT 1,
            no_delete_channel INTEGER DEFAULT 1,
            no_delete_role INTEGER DEFAULT 1,
            no_create_role INTEGER DEFAULT 1,
            no_rename_guild INTEGER DEFAULT 1,
            no_change_icon INTEGER DEFAULT 1,
            slowmode INTEGER DEFAULT 1
        )
    """)

    # Whitelist ผู้ที่ได้รับอนุญาต
    c.execute("""
        CREATE TABLE IF NOT EXISTS protection_whitelist (
            guild_id INTEGER,
            user_id INTEGER,
            can_create_channel INTEGER DEFAULT 0,
            can_delete_channel INTEGER DEFAULT 0,
            can_delete_role INTEGER DEFAULT 0,
            can_create_role INTEGER DEFAULT 0,
            can_rename_guild INTEGER DEFAULT 0,
            can_change_icon INTEGER DEFAULT 0,
            PRIMARY KEY (guild_id, user_id)
        )
    """)

    conn.commit()
    conn.close()

# ---- ฟังก์ชันช่วยเหลือ DB ----

def get_user(user_id: int, guild_id: int):
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute("SELECT * FROM users WHERE user_id = ?", (user_id,))
    row = c.fetchone()
    if not row:
        c.execute("INSERT INTO users (user_id, guild_id) VALUES (?, ?)", (user_id, guild_id))
        conn.commit()
        c.execute("SELECT * FROM users WHERE user_id = ?", (user_id,))
        row = c.fetchone()
    conn.close()
    cols = ["user_id","guild_id","cash","bank","exp","level","hp","max_hp","damage","drop_rate","sell_bonus","job","job_level","nickname","last_job","last_pig","last_lottery"]
    return dict(zip(cols, row))

def set_user(user_id: int, **kwargs):
    if not kwargs:
        return
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    sets = ", ".join(f"{k} = ?" for k in kwargs)
    vals = list(kwargs.values()) + [user_id]
    c.execute(f"UPDATE users SET {sets} WHERE user_id = ?", vals)
    conn.commit()
    conn.close()

def get_protection(guild_id: int):
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute("SELECT * FROM guild_protection WHERE guild_id = ?", (guild_id,))
    row = c.fetchone()
    if not row:
        c.execute("INSERT INTO guild_protection (guild_id) VALUES (?)", (guild_id,))
        conn.commit()
        c.execute("SELECT * FROM guild_protection WHERE guild_id = ?", (guild_id,))
        row = c.fetchone()
    conn.close()
    cols = ["guild_id","enabled","no_create_channel","no_delete_channel","no_delete_role","no_create_role","no_rename_guild","no_change_icon","slowmode"]
    return dict(zip(cols, row))

def get_whitelist(guild_id: int, user_id: int):
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute("SELECT * FROM protection_whitelist WHERE guild_id = ? AND user_id = ?", (guild_id, user_id))
    row = c.fetchone()
    conn.close()
    if not row:
        return None
    cols = ["guild_id","user_id","can_create_channel","can_delete_channel","can_delete_role","can_create_role","can_rename_guild","can_change_icon"]
    return dict(zip(cols, row))

def is_owner(user: discord.User | discord.Member) -> bool:
    return str(user).lower() == OWNER_USERNAME.lower() or (hasattr(user, 'name') and user.name.lower() == OWNER_USERNAME.lower().split('#')[0])

import time

# ============================================================
# Events
# ============================================================

@bot.event
async def on_ready():
    init_db()
    print(f"✅ บอทออนไลน์แล้ว: {bot.user}")
    try:
        synced = await tree.sync()
        print(f"✅ Sync คำสั่ง Slash {len(synced)} คำสั่ง")
    except Exception as e:
        print(f"❌ Sync ล้มเหลว: {e}")
    lottery_announce.start()

# ---- ป้องกันการสร้าง Channel ----
@bot.event
async def on_guild_channel_create(channel):
    prot = get_protection(channel.guild.id)
    if not prot["enabled"] or not prot["no_create_channel"]:
        return
    async for entry in channel.guild.audit_logs(limit=1, action=discord.AuditLogAction.channel_create):
        actor = entry.user
        if actor.bot:
            return
        wl = get_whitelist(channel.guild.id, actor.id)
        if wl and wl["can_create_channel"]:
            return
        await channel.delete(reason="🛡️ ป้องกันการสร้าง Channel")
        try:
            await actor.send(f"⛔ เซิร์ฟเวอร์นี้ถูกป้องกัน ห้ามสร้าง Channel")
        except:
            pass

# ---- ป้องกันการลบ Channel ----
@bot.event
async def on_guild_channel_delete(channel):
    prot = get_protection(channel.guild.id)
    if not prot["enabled"] or not prot["no_delete_channel"]:
        return
    async for entry in channel.guild.audit_logs(limit=1, action=discord.AuditLogAction.channel_delete):
        actor = entry.user
        if actor.bot:
            return
        wl = get_whitelist(channel.guild.id, actor.id)
        if wl and wl["can_delete_channel"]:
            return
        # สร้าง Channel ขึ้นมาใหม่
        try:
            if isinstance(channel, discord.TextChannel):
                new_ch = await channel.guild.create_text_channel(channel.name, category=channel.category)
            elif isinstance(channel, discord.VoiceChannel):
                new_ch = await channel.guild.create_voice_channel(channel.name, category=channel.category)
            else:
                new_ch = await channel.guild.create_text_channel(channel.name)
            await new_ch.send(f"⛔ **{actor.mention}** พยายามลบ Channel นี้ แต่ถูกป้องกันไว้แล้ว!")
        except:
            pass
        try:
            await actor.send(f"⛔ เซิร์ฟเวอร์นี้ถูกป้องกัน ห้ามลบ Channel")
        except:
            pass

# ---- ป้องกันการสร้าง Role ----
@bot.event
async def on_guild_role_create(role):
    prot = get_protection(role.guild.id)
    if not prot["enabled"] or not prot["no_create_role"]:
        return
    async for entry in role.guild.audit_logs(limit=1, action=discord.AuditLogAction.role_create):
        actor = entry.user
        if actor.bot:
            return
        wl = get_whitelist(role.guild.id, actor.id)
        if wl and wl["can_create_role"]:
            return
        await role.delete(reason="🛡️ ป้องกันการสร้าง Role")
        try:
            await actor.send(f"⛔ เซิร์ฟเวอร์นี้ถูกป้องกัน ห้ามสร้าง Role")
        except:
            pass

# ---- ป้องกันการลบ Role ----
@bot.event
async def on_guild_role_delete(role):
    prot = get_protection(role.guild.id)
    if not prot["enabled"] or not prot["no_delete_role"]:
        return
    async for entry in role.guild.audit_logs(limit=1, action=discord.AuditLogAction.role_delete):
        actor = entry.user
        if actor.bot:
            return
        wl = get_whitelist(role.guild.id, actor.id)
        if wl and wl["can_delete_role"]:
            return
        try:
            new_role = await role.guild.create_role(name=role.name, permissions=role.permissions, color=role.color)
            await actor.send(f"⛔ เซิร์ฟเวอร์นี้ถูกป้องกัน ห้ามลบ Role (Role ถูกสร้างคืนแล้ว)")
        except:
            pass

# ---- ป้องกันการเปลี่ยนชื่อ/รูปเซิร์ฟเวอร์ ----
@bot.event
async def on_guild_update(before, after):
    prot = get_protection(after.id)
    if not prot["enabled"]:
        return
    async for entry in after.audit_logs(limit=1, action=discord.AuditLogAction.guild_update):
        actor = entry.user
        if actor.bot:
            return
        wl = get_whitelist(after.id, actor.id)
        # ชื่อเซิร์ฟเวอร์เปลี่ยน
        if prot["no_rename_guild"] and before.name != after.name:
            if not (wl and wl["can_rename_guild"]):
                await after.edit(name=before.name, reason="🛡️ ป้องกันการเปลี่ยนชื่อเซิร์ฟเวอร์")
                try:
                    await actor.send(f"⛔ เซิร์ฟเวอร์นี้ถูกป้องกัน ห้ามเปลี่ยนชื่อเซิร์ฟเวอร์")
                except:
                    pass
        # รูปปกเซิร์ฟเวอร์เปลี่ยน
        if prot["no_change_icon"] and before.icon != after.icon:
            if not (wl and wl["can_change_icon"]):
                icon_bytes = await before.icon.read() if before.icon else None
                await after.edit(icon=icon_bytes, reason="🛡️ ป้องกันการเปลี่ยนรูปปก")
                try:
                    await actor.send(f"⛔ เซิร์ฟเวอร์นี้ถูกป้องกัน ห้ามเปลี่ยนรูปปกเซิร์ฟเวอร์")
                except:
                    pass

# ============================================================
# คำสั่ง /setup — เปิดระบบป้องกัน
# ============================================================
@tree.command(name="setup", description="เปิดระบบป้องกันเซิร์ฟเวอร์")
@app_commands.checks.has_permissions(administrator=True)
async def cmd_setup(interaction: discord.Interaction):
    await interaction.response.defer(ephemeral=True)
    guild = interaction.guild
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute("INSERT OR REPLACE INTO guild_protection (guild_id, enabled, no_create_channel, no_delete_channel, no_delete_role, no_create_role, no_rename_guild, no_change_icon, slowmode) VALUES (?,1,1,1,1,1,1,1,1)", (guild.id,))
    conn.commit()
    conn.close()

    # ตั้ง Slowmode 30 วินาทีทุก Text Channel
    failed = 0
    for ch in guild.text_channels:
        try:
            await ch.edit(slowmode_delay=30)
        except:
            failed += 1

    embed = discord.Embed(
        title="🛡️ ระบบป้องกันเซิร์ฟเวอร์เปิดแล้ว",
        color=discord.Color.green()
    )
    embed.add_field(name="✅ ห้ามสร้าง Channel", value="เปิด", inline=True)
    embed.add_field(name="✅ ห้ามลบ Channel", value="เปิด", inline=True)
    embed.add_field(name="✅ ห้ามลบ Role", value="เปิด", inline=True)
    embed.add_field(name="✅ ห้ามสร้าง Role", value="เปิด", inline=True)
    embed.add_field(name="✅ ห้ามเปลี่ยนชื่อดิส", value="เปิด", inline=True)
    embed.add_field(name="✅ ห้ามเปลี่ยนรูปปก", value="เปิด", inline=True)
    embed.add_field(name="🐢 Slowmode ทุก Channel", value="30 วินาที", inline=True)
    if failed:
        embed.set_footer(text=f"⚠️ ตั้ง Slowmode ไม่ได้ {failed} Channel (ไม่มีสิทธิ์)")
    await interaction.followup.send(embed=embed)

# ============================================================
# คำสั่ง /protection_off — ปิดระบบป้องกัน
# ============================================================
@tree.command(name="protection_off", description="ปิดระบบป้องกันเซิร์ฟเวอร์")
@app_commands.checks.has_permissions(administrator=True)
async def cmd_prot_off(interaction: discord.Interaction):
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute("UPDATE guild_protection SET enabled = 0 WHERE guild_id = ?", (interaction.guild.id,))
    conn.commit()
    conn.close()
    await interaction.response.send_message("🔓 ระบบป้องกันถูกปิดแล้ว", ephemeral=True)

# ============================================================
# คำสั่ง /permission — เพิ่มสิทธิ์ยกเว้น
# ============================================================
class PermissionSelect(discord.ui.View):
    def __init__(self, target_id: int, guild_id: int):
        super().__init__(timeout=60)
        self.target_id = target_id
        self.guild_id = guild_id
        self.selected = {
            "can_create_channel": False,
            "can_delete_channel": False,
            "can_delete_role": False,
            "can_create_role": False,
            "can_rename_guild": False,
            "can_change_icon": False,
        }

    @discord.ui.button(label="✅ สร้าง Channel", style=discord.ButtonStyle.secondary, custom_id="cc")
    async def toggle_cc(self, interaction: discord.Interaction, btn: discord.ui.Button):
        self.selected["can_create_channel"] = not self.selected["can_create_channel"]
        btn.style = discord.ButtonStyle.success if self.selected["can_create_channel"] else discord.ButtonStyle.secondary
        await interaction.response.edit_message(view=self)

    @discord.ui.button(label="✅ ลบ Channel", style=discord.ButtonStyle.secondary, custom_id="dc")
    async def toggle_dc(self, interaction: discord.Interaction, btn: discord.ui.Button):
        self.selected["can_delete_channel"] = not self.selected["can_delete_channel"]
        btn.style = discord.ButtonStyle.success if self.selected["can_delete_channel"] else discord.ButtonStyle.secondary
        await interaction.response.edit_message(view=self)

    @discord.ui.button(label="✅ ลบ Role", style=discord.ButtonStyle.secondary, custom_id="dr")
    async def toggle_dr(self, interaction: discord.Interaction, btn: discord.ui.Button):
        self.selected["can_delete_role"] = not self.selected["can_delete_role"]
        btn.style = discord.ButtonStyle.success if self.selected["can_delete_role"] else discord.ButtonStyle.secondary
        await interaction.response.edit_message(view=self)

    @discord.ui.button(label="✅ สร้าง Role", style=discord.ButtonStyle.secondary, custom_id="cr")
    async def toggle_cr(self, interaction: discord.Interaction, btn: discord.ui.Button):
        self.selected["can_create_role"] = not self.selected["can_create_role"]
        btn.style = discord.ButtonStyle.success if self.selected["can_create_role"] else discord.ButtonStyle.secondary
        await interaction.response.edit_message(view=self)

    @discord.ui.button(label="✅ เปลี่ยนชื่อดิส", style=discord.ButtonStyle.secondary, custom_id="rg")
    async def toggle_rg(self, interaction: discord.Interaction, btn: discord.ui.Button):
        self.selected["can_rename_guild"] = not self.selected["can_rename_guild"]
        btn.style = discord.ButtonStyle.success if self.selected["can_rename_guild"] else discord.ButtonStyle.secondary
        await interaction.response.edit_message(view=self)

    @discord.ui.button(label="✅ เปลี่ยนรูปปก", style=discord.ButtonStyle.secondary, custom_id="ci")
    async def toggle_ci(self, interaction: discord.Interaction, btn: discord.ui.Button):
        self.selected["can_change_icon"] = not self.selected["can_change_icon"]
        btn.style = discord.ButtonStyle.success if self.selected["can_change_icon"] else discord.ButtonStyle.secondary
        await interaction.response.edit_message(view=self)

    @discord.ui.button(label="💾 บันทึก", style=discord.ButtonStyle.primary, row=1)
    async def save(self, interaction: discord.Interaction, btn: discord.ui.Button):
        conn = sqlite3.connect(DB_FILE)
        c = conn.cursor()
        c.execute("""
            INSERT OR REPLACE INTO protection_whitelist
            (guild_id, user_id, can_create_channel, can_delete_channel, can_delete_role, can_create_role, can_rename_guild, can_change_icon)
            VALUES (?,?,?,?,?,?,?,?)
        """, (
            self.guild_id, self.target_id,
            int(self.selected["can_create_channel"]),
            int(self.selected["can_delete_channel"]),
            int(self.selected["can_delete_role"]),
            int(self.selected["can_create_role"]),
            int(self.selected["can_rename_guild"]),
            int(self.selected["can_change_icon"]),
        ))
        conn.commit()
        conn.close()
        perms = [k.replace("can_","").replace("_"," ") for k,v in self.selected.items() if v]
        desc = ", ".join(perms) if perms else "ไม่มีสิทธิ์พิเศษ"
        await interaction.response.edit_message(
            content=f"✅ บันทึกสิทธิ์ให้ <@{self.target_id}> แล้ว: **{desc}**",
            view=None
        )

@tree.command(name="permission", description="เพิ่มสิทธิ์ยกเว้นระบบป้องกันให้ผู้ใช้/บอท")
@app_commands.checks.has_permissions(administrator=True)
@app_commands.describe(member="ผู้ใช้หรือบอทที่ต้องการเพิ่มสิทธิ์")
async def cmd_permission(interaction: discord.Interaction, member: discord.Member):
    view = PermissionSelect(member.id, interaction.guild.id)
    await interaction.response.send_message(
        f"🔐 กดเลือกสิทธิ์ที่ต้องการให้ **{member.display_name}** ทำได้:",
        view=view,
        ephemeral=True
    )

# ============================================================
# ระบบเกม — /job (ทำงาน cooldown 30 วิ)
# ============================================================
@tree.command(name="job", description="ทำงานรับเงิน (cooldown 30 วินาที)")
async def cmd_job(interaction: discord.Interaction):
    u = get_user(interaction.user.id, interaction.guild.id)
    now = time.time()
    diff = now - u["last_job"]
    if diff < 30:
        remain = int(30 - diff)
        await interaction.response.send_message(f"⏰ ต้องรออีก **{remain} วินาที** ก่อนทำงานได้อีก", ephemeral=True)
        return
    job = u["job"] or "ฟรีแลนซ์"
    job_lv = u["job_level"]
    base = random.randint(50, 200) * job_lv
    exp_gain = random.randint(5, 20)
    new_cash = u["cash"] + base
    new_exp = u["exp"] + exp_gain
    new_lv = u["level"]
    if new_exp >= new_lv * 100:
        new_exp -= new_lv * 100
        new_lv += 1
    set_user(interaction.user.id, cash=new_cash, exp=new_exp, level=new_lv, last_job=now)
    embed = discord.Embed(title="💼 ทำงานสำเร็จ!", color=discord.Color.gold())
    embed.add_field(name="อาชีพ", value=job, inline=True)
    embed.add_field(name="เงินที่ได้", value=f"+{base:,} coins", inline=True)
    embed.add_field(name="EXP ที่ได้", value=f"+{exp_gain} exp", inline=True)
    if new_lv > u["level"]:
        embed.add_field(name="🎉 เลเวลอัพ!", value=f"Level {new_lv}", inline=False)
    await interaction.response.send_message(embed=embed)

# ============================================================
# ระบบเกม — /slot (สล็อต)
# ============================================================
SLOT_SYMBOLS = ["🍒", "🍋", "🔔", "⭐", "💎", "7️⃣"]

@tree.command(name="slot", description="ปั่นสล็อต")
@app_commands.describe(bet="จำนวนเงินที่เดิมพัน")
async def cmd_slot(interaction: discord.Interaction, bet: int):
    u = get_user(interaction.user.id, interaction.guild.id)
    if bet <= 0:
        await interaction.response.send_message("❌ เดิมพันต้องมากกว่า 0", ephemeral=True)
        return
    if u["cash"] < bet:
        await interaction.response.send_message("❌ เงินสดไม่พอ", ephemeral=True)
        return
    s = [random.choice(SLOT_SYMBOLS) for _ in range(3)]
    result_str = " | ".join(s)
    if s[0] == s[1] == s[2]:
        if s[0] == "💎":
            mult = 10
        elif s[0] == "7️⃣":
            mult = 7
        elif s[0] == "⭐":
            mult = 5
        else:
            mult = 3
        win = bet * mult
        set_user(interaction.user.id, cash=u["cash"] - bet + win)
        desc = f"🎉 **JACKPOT!** คุณชนะ **{win:,} coins** (x{mult})"
        color = discord.Color.gold()
    elif s[0] == s[1] or s[1] == s[2] or s[0] == s[2]:
        win = int(bet * 1.5)
        set_user(interaction.user.id, cash=u["cash"] - bet + win)
        desc = f"✅ สองตัวตรง! คุณได้ **{win:,} coins**"
        color = discord.Color.green()
    else:
        set_user(interaction.user.id, cash=u["cash"] - bet)
        desc = f"❌ เสีย **{bet:,} coins**"
        color = discord.Color.red()
    embed = discord.Embed(title=f"🎰 {result_str}", description=desc, color=color)
    await interaction.response.send_message(embed=embed)

# ============================================================
# ระบบเกม — /หวย (ซื้อลอตเตอรี่)
# ============================================================
LOTTERY_PRICE = 100

@tree.command(name="หวย", description="ซื้อล็อตเตอรี่ (100 coins ต่อใบ)")
async def cmd_lottery_buy(interaction: discord.Interaction):
    u = get_user(interaction.user.id, interaction.guild.id)
    if u["cash"] < LOTTERY_PRICE:
        await interaction.response.send_message(f"❌ ต้องมีเงิน {LOTTERY_PRICE} coins", ephemeral=True)
        return
    ticket = f"{random.randint(0,9)}{random.randint(0,9)}{random.randint(0,9)}{random.randint(0,9)}{random.randint(0,9)}{random.randint(0,9)}"
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute("INSERT INTO lottery (user_id, ticket_number, bought_at) VALUES (?,?,?)", (interaction.user.id, ticket, time.time()))
    conn.commit()
    conn.close()
    set_user(interaction.user.id, cash=u["cash"] - LOTTERY_PRICE)
    embed = discord.Embed(title="🎟️ ซื้อล็อตเตอรี่สำเร็จ!", color=discord.Color.blue())
    embed.add_field(name="หมายเลข", value=f"**{ticket}**", inline=True)
    embed.add_field(name="ราคา", value=f"{LOTTERY_PRICE} coins", inline=True)
    embed.set_footer(text="รอประกาศผลทุกชั่วโมง!")
    await interaction.response.send_message(embed=embed)

# ============================================================
# ระบบเกม — /ตรวจล็อตเตอรี่
# ============================================================
LOTTERY_PRIZES = [
    ("รางวัลที่ 1 (6 หลัก)", 50000),
    ("รางวัลที่ 2 (5 หลัก)", 20000),
    ("รางวัลที่ 3 (4 หลัก)", 5000),
    ("รางวัลที่ 4 (3 หลัก)", 1000),
    ("รางวัลที่ 5 (2 หลัก)", 200),
]

@tree.command(name="ตรวจล็อตเตอรี่", description="ตรวจผลล็อตเตอรี่ของคุณ")
async def cmd_lottery_check(interaction: discord.Interaction):
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute("SELECT numbers, draw_time FROM lottery_result WHERE id = 1")
    row = c.fetchone()
    winning = row[0] if row else ""
    draw_time = row[1] if row else 0
    c.execute("SELECT ticket_number FROM lottery WHERE user_id = ?", (interaction.user.id,))
    tickets = [r[0] for r in c.fetchall()]
    conn.close()

    if not winning:
        await interaction.response.send_message("⏳ ยังไม่มีผลออกครับ รอประกาศผลก่อน", ephemeral=True)
        return
    if not tickets:
        await interaction.response.send_message("❌ คุณไม่มีล็อตเตอรี่ในมือ", ephemeral=True)
        return

    u = get_user(interaction.user.id, interaction.guild.id)
    total_win = 0
    results = []
    for t in tickets:
        won = None
        if t == winning:
            won = LOTTERY_PRIZES[0]
        elif t[1:] == winning[1:]:
            won = LOTTERY_PRIZES[1]
        elif t[2:] == winning[2:]:
            won = LOTTERY_PRIZES[2]
        elif t[3:] == winning[3:]:
            won = LOTTERY_PRIZES[3]
        elif t[4:] == winning[4:]:
            won = LOTTERY_PRIZES[4]
        if won:
            total_win += won[1]
            results.append(f"🎟️ `{t}` → **{won[0]}** +{won[1]:,} coins")
        else:
            results.append(f"🎟️ `{t}` → ไม่ถูก")

    if total_win > 0:
        set_user(interaction.user.id, cash=u["cash"] + total_win)
    embed = discord.Embed(title="🎟️ ผลตรวจล็อตเตอรี่", color=discord.Color.gold() if total_win > 0 else discord.Color.greyple())
    embed.add_field(name=f"เลขที่ออก: **{winning}**", value="\n".join(results[:10]), inline=False)
    if total_win > 0:
        embed.add_field(name="💰 รวมที่ได้", value=f"{total_win:,} coins", inline=False)
    await interaction.response.send_message(embed=embed)

# ---- Task ประกาศลอตเตอรี่ทุกชั่วโมง ----
@tasks.loop(hours=1)
async def lottery_announce():
    winning = "".join([str(random.randint(0,9)) for _ in range(6)])
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute("UPDATE lottery_result SET numbers = ?, draw_time = ? WHERE id = 1", (winning, time.time()))
    conn.commit()
    conn.close()
    # ประกาศในทุก Guild ที่มี channel lottery หรือ channel แรกที่บอทเข้าถึงได้
    for guild in bot.guilds:
        ch = discord.utils.get(guild.text_channels, name="lottery")
        if not ch:
            ch = discord.utils.get(guild.text_channels, name="ผลหวย")
        if not ch:
            for _ch in guild.text_channels:
                if _ch.permissions_for(guild.me).send_messages:
                    ch = _ch
                    break
        if ch:
            embed = discord.Embed(
                title="🎰 ประกาศผลล็อตเตอรี่!",
                description=f"## เลขที่ออก: **{winning}**\nใช้คำสั่ง `/ตรวจล็อตเตอรี่` เพื่อตรวจสลากของคุณ",
                color=discord.Color.gold()
            )
            embed.set_footer(text=f"รอบถัดไปในอีก 1 ชั่วโมง")
            try:
                await ch.send(embed=embed)
            except:
                pass

# ============================================================
# ระบบเกม — /เลี้ยงหมู (cooldown 10 วิ)
# ============================================================
@tree.command(name="เลี้ยงหมู", description="เลี้ยงหมูรับเงินน้อย (cooldown 10 วินาที)")
async def cmd_pig(interaction: discord.Interaction):
    u = get_user(interaction.user.id, interaction.guild.id)
    now = time.time()
    diff = now - u["last_pig"]
    if diff < 10:
        remain = round(10 - diff, 1)
        await interaction.response.send_message(f"🐷 หมูยังไม่หิว รอ **{remain} วินาที** อีก", ephemeral=True)
        return
    earned = random.randint(5, 20)
    set_user(interaction.user.id, cash=u["cash"] + earned, last_pig=now)
    await interaction.response.send_message(f"🐷 คุณเลี้ยงหมูและได้ **+{earned} coins**")

# ============================================================
# ระบบเกม — /งานสังหาร
# ============================================================
KILL_ITEMS = {
    "ฆ่าหมู": ("เนื้อหมูดิบ", 50),
    "ฆ่าไก่": ("เนื้อไก่ดิบ", 30),
    "ฆ่าวัว": ("เนื้อวัวดิบ", 80),
}

class KillSelect(discord.ui.View):
    def __init__(self, user_id: int):
        super().__init__(timeout=30)
        self.user_id = user_id

    @discord.ui.button(label="🐷 ฆ่าหมู", style=discord.ButtonStyle.primary)
    async def kill_pig(self, interaction: discord.Interaction, btn: discord.ui.Button):
        await self._do_kill(interaction, "ฆ่าหมู")

    @discord.ui.button(label="🐔 ฆ่าไก่", style=discord.ButtonStyle.primary)
    async def kill_chicken(self, interaction: discord.Interaction, btn: discord.ui.Button):
        await self._do_kill(interaction, "ฆ่าไก่")

    @discord.ui.button(label="🐄 ฆ่าวัว", style=discord.ButtonStyle.primary)
    async def kill_cow(self, interaction: discord.Interaction, btn: discord.ui.Button):
        await self._do_kill(interaction, "ฆ่าวัว")

    async def _do_kill(self, interaction: discord.Interaction, action: str):
        item, qty = KILL_ITEMS[action]
        conn = sqlite3.connect(DB_FILE)
        c = conn.cursor()
        c.execute("SELECT id, quantity FROM inventory WHERE user_id = ? AND item_name = ?", (self.user_id, item))
        row = c.fetchone()
        if row:
            c.execute("UPDATE inventory SET quantity = ? WHERE id = ?", (row[1] + qty, row[0]))
        else:
            c.execute("INSERT INTO inventory (user_id, item_name, quantity, item_type) VALUES (?,?,?,'raw')", (self.user_id, item, qty))
        conn.commit()
        conn.close()
        await interaction.response.edit_message(
            content=f"🔪 คุณได้ **{item} x{qty}** — ใช้ `/แปรรูป` เพื่อแปรรูปรับเงินเยอะขึ้น!",
            view=None
        )

@tree.command(name="งานสังหาร", description="ฆ่าสัตว์เพื่อเอาวัตถุดิบ")
async def cmd_kill(interaction: discord.Interaction):
    view = KillSelect(interaction.user.id)
    await interaction.response.send_message("🔪 เลือกสัตว์ที่ต้องการ:", view=view, ephemeral=True)

# ============================================================
# ระบบเกม — /แปรรูป
# ============================================================
PROCESS_MAP = {
    "เนื้อหมูดิบ": ("เนื้อหมูแปรรูป", 200, 30),
    "เนื้อไก่ดิบ": ("เนื้อไก่แปรรูป", 120, 30),
    "เนื้อวัวดิบ": ("เนื้อวัวแปรรูป", 350, 30),
}

@tree.command(name="แปรรูป", description="แปรรูปวัตถุดิบเพื่อขาย (รอ 30 วินาที)")
async def cmd_process(interaction: discord.Interaction):
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute("SELECT item_name, quantity FROM inventory WHERE user_id = ? AND item_type = 'raw'", (interaction.user.id,))
    raws = c.fetchall()
    conn.close()
    if not raws:
        await interaction.response.send_message("❌ ไม่มีวัตถุดิบดิบให้แปรรูป", ephemeral=True)
        return
    await interaction.response.defer()
    results = []
    for item_name, qty in raws:
        if item_name not in PROCESS_MAP:
            continue
        out_name, price_each, wait_sec = PROCESS_MAP[item_name]
        # ลบของดิบ
        conn = sqlite3.connect(DB_FILE)
        c = conn.cursor()
        c.execute("DELETE FROM inventory WHERE user_id = ? AND item_name = ?", (interaction.user.id, item_name))
        conn.commit()
        conn.close()
        await asyncio.sleep(wait_sec)
        # เพิ่มของแปรรูป
        total = qty * price_each
        u = get_user(interaction.user.id, interaction.guild.id)
        set_user(interaction.user.id, cash=u["cash"] + total)
        results.append(f"✅ **{item_name} x{qty}** → **{out_name}** ขายได้ **+{total:,} coins**")
    if results:
        await interaction.followup.send("\n".join(results))
    else:
        await interaction.followup.send("❌ ไม่พบวัตถุดิบที่แปรรูปได้")

# ============================================================
# ระบบเกม — /ซื้อของ (ร้านค้า)
# ============================================================
@tree.command(name="ซื้อของ", description="เปิดร้านค้า")
async def cmd_shop(interaction: discord.Interaction):
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute("SELECT name, item_type, price, description FROM items ORDER BY price")
    items = c.fetchall()
    conn.close()
    if not items:
        await interaction.response.send_message("🏪 ร้านค้าว่างเปล่า แอดมินต้องสร้างไอเทมก่อน", ephemeral=True)
        return
    embed = discord.Embed(title="🏪 ร้านค้า", color=discord.Color.blue())
    for name, itype, price, desc in items:
        type_icon = "⚔️" if itype == "weapon" else "🔧" if itype == "craft" else "📦"
        embed.add_field(name=f"{type_icon} {name}", value=f"ราคา: **{price:,} coins**\n{desc}", inline=True)
    embed.set_footer(text="ใช้ /ซื้อ <ชื่อของ> เพื่อซื้อ")
    await interaction.response.send_message(embed=embed)

@tree.command(name="ซื้อ", description="ซื้อไอเทมจากร้านค้า")
@app_commands.describe(item_name="ชื่อไอเทม", quantity="จำนวน")
async def cmd_buy(interaction: discord.Interaction, item_name: str, quantity: int = 1):
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute("SELECT name, item_type, price FROM items WHERE name = ?", (item_name,))
    row = c.fetchone()
    conn.close()
    if not row:
        await interaction.response.send_message(f"❌ ไม่พบไอเทม '{item_name}'", ephemeral=True)
        return
    name, itype, price = row
    total = price * quantity
    u = get_user(interaction.user.id, interaction.guild.id)
    if u["cash"] < total:
        await interaction.response.send_message(f"❌ เงินไม่พอ ต้องการ {total:,} coins", ephemeral=True)
        return
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute("SELECT id, quantity FROM inventory WHERE user_id = ? AND item_name = ?", (interaction.user.id, name))
    existing = c.fetchone()
    if existing:
        c.execute("UPDATE inventory SET quantity = ? WHERE id = ?", (existing[1] + quantity, existing[0]))
    else:
        c.execute("INSERT INTO inventory (user_id, item_name, quantity, item_type) VALUES (?,?,?,?)", (interaction.user.id, name, quantity, itype))
    conn.commit()
    conn.close()
    set_user(interaction.user.id, cash=u["cash"] - total)
    await interaction.response.send_message(f"✅ ซื้อ **{name} x{quantity}** เสียเงิน **{total:,} coins**")

# ============================================================
# ระบบเกม — /ดูของในกระเป๋า
# ============================================================
@tree.command(name="ดูของในกระเป๋า", description="ดูของที่มีในกระเป๋า")
async def cmd_inventory(interaction: discord.Interaction):
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute("SELECT item_name, quantity, item_type FROM inventory WHERE user_id = ? ORDER BY item_type, item_name", (interaction.user.id,))
    items = c.fetchall()
    conn.close()
    if not items:
        await interaction.response.send_message("🎒 กระเป๋าว่างเปล่า", ephemeral=True)
        return
    embed = discord.Embed(title=f"🎒 กระเป๋าของ {interaction.user.display_name}", color=discord.Color.orange())
    for name, qty, itype in items:
        icon = "⚔️" if itype == "weapon" else "🔧" if itype == "craft" else "🥩" if itype == "raw" else "📦"
        embed.add_field(name=f"{icon} {name}", value=f"x{qty}", inline=True)
    await interaction.response.send_message(embed=embed)

# ============================================================
# ระบบเกม — /ดูราคาตลาดโลก
# ============================================================
MARKET_PRICES = {
    "เนื้อหมูแปรรูป": random.randint(180, 250),
    "เนื้อไก่แปรรูป": random.randint(100, 150),
    "เนื้อวัวแปรรูป": random.randint(300, 450),
}
last_price_update = 0

@tree.command(name="ดูราคาตลาดโลก", description="ดูราคาตลาดสินค้าโลก")
async def cmd_market_price(interaction: discord.Interaction):
    global MARKET_PRICES, last_price_update
    now = time.time()
    if now - last_price_update > 300:
        for k in MARKET_PRICES:
            base = {"เนื้อหมูแปรรูป": 200, "เนื้อไก่แปรรูป": 120, "เนื้อวัวแปรรูป": 350}[k]
            MARKET_PRICES[k] = int(base * random.uniform(0.8, 1.4))
        last_price_update = now
    embed = discord.Embed(title="🌏 ราคาตลาดโลก", color=discord.Color.teal())
    for name, price in MARKET_PRICES.items():
        embed.add_field(name=name, value=f"**{price:,} coins**", inline=True)
    embed.set_footer(text="ราคาจะเปลี่ยนทุก 5 นาที")
    await interaction.response.send_message(embed=embed)

# ============================================================
# ระบบเกม — /ขายของ (ตลาด peer-to-peer)
# ============================================================
@tree.command(name="ขายของ", description="ลงขายของในตลาด (ได้เงินทันที ผู้ซื้อรับของต่อ)")
@app_commands.describe(item_name="ชื่อไอเทม", quantity="จำนวน", price_each="ราคาต่อชิ้น")
async def cmd_sell(interaction: discord.Interaction, item_name: str, quantity: int, price_each: int):
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute("SELECT id, quantity FROM inventory WHERE user_id = ? AND item_name = ?", (interaction.user.id, item_name))
    row = c.fetchone()
    if not row or row[1] < quantity:
        conn.close()
        await interaction.response.send_message("❌ ของไม่พอ", ephemeral=True)
        return
    new_qty = row[1] - quantity
    if new_qty == 0:
        c.execute("DELETE FROM inventory WHERE id = ?", (row[0],))
    else:
        c.execute("UPDATE inventory SET quantity = ? WHERE id = ?", (new_qty, row[0]))
    total = price_each * quantity
    c.execute("INSERT INTO market (seller_id, item_name, quantity, price_each, listed_at) VALUES (?,?,?,?,?)",
              (interaction.user.id, item_name, quantity, price_each, time.time()))
    conn.commit()
    conn.close()
    u = get_user(interaction.user.id, interaction.guild.id)
    set_user(interaction.user.id, cash=u["cash"] + total)
    await interaction.response.send_message(f"🏷️ ลงขาย **{item_name} x{quantity}** ราคา **{total:,} coins** และได้เงินทันที!")

@tree.command(name="ตลาด", description="ดูของในตลาดซื้อขาย")
async def cmd_market(interaction: discord.Interaction):
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute("SELECT id, seller_id, item_name, quantity, price_each FROM market ORDER BY listed_at DESC LIMIT 20")
    listings = c.fetchall()
    conn.close()
    if not listings:
        await interaction.response.send_message("🏷️ ตลาดว่างเปล่า", ephemeral=True)
        return
    embed = discord.Embed(title="🏷️ ตลาดซื้อขาย", color=discord.Color.purple())
    for lid, seller_id, iname, qty, price in listings:
        seller = interaction.guild.get_member(seller_id)
        seller_name = seller.display_name if seller else f"ID:{seller_id}"
        embed.add_field(
            name=f"#{lid} {iname} x{qty}",
            value=f"💰 {price:,}/ชิ้น | ผู้ขาย: {seller_name}\nใช้ `/ซื้อตลาด {lid}` เพื่อซื้อ",
            inline=False
        )
    await interaction.response.send_message(embed=embed)

@tree.command(name="ซื้อตลาด", description="ซื้อของจากตลาด")
@app_commands.describe(listing_id="หมายเลขรายการ")
async def cmd_buy_market(interaction: discord.Interaction, listing_id: int):
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute("SELECT seller_id, item_name, quantity, price_each FROM market WHERE id = ?", (listing_id,))
    row = c.fetchone()
    if not row:
        conn.close()
        await interaction.response.send_message("❌ ไม่พบรายการนี้", ephemeral=True)
        return
    seller_id, iname, qty, price = row
    total = qty * price
    u = get_user(interaction.user.id, interaction.guild.id)
    if u["cash"] < total:
        conn.close()
        await interaction.response.send_message(f"❌ เงินไม่พอ ต้องการ {total:,} coins", ephemeral=True)
        return
    c.execute("DELETE FROM market WHERE id = ?", (listing_id,))
    # เพิ่มของในกระเป๋า
    c.execute("SELECT id, quantity FROM inventory WHERE user_id = ? AND item_name = ?", (interaction.user.id, iname))
    existing = c.fetchone()
    if existing:
        c.execute("UPDATE inventory SET quantity = ? WHERE id = ?", (existing[1] + qty, existing[0]))
    else:
        c.execute("INSERT INTO inventory (user_id, item_name, quantity) VALUES (?,?,?)", (interaction.user.id, iname, qty))
    conn.commit()
    conn.close()
    set_user(interaction.user.id, cash=u["cash"] - total)
    await interaction.response.send_message(f"✅ ซื้อ **{iname} x{qty}** จากตลาดด้วยเงิน **{total:,} coins**!")

# ============================================================
# ระบบเกม — /สมัครงาน
# ============================================================
JOBS = ["นักรบ", "เกษตรกร", "พ่อค้า", "นักล่า", "แพทย์", "นักเวทย์"]

class JobModal(discord.ui.Modal, title="📋 สมัครงาน"):
    def __init__(self, job_name: str):
        super().__init__()
        self.job_name = job_name
        self.reason = discord.ui.TextInput(
            label="เหตุผลที่สมัคร",
            placeholder="บอกเหตุผลที่ต้องการสมัครงานนี้...",
            max_length=200
        )
        self.add_item(self.reason)

    async def on_submit(self, interaction: discord.Interaction):
        set_user(interaction.user.id, job=self.job_name, job_level=1)
        embed = discord.Embed(
            title="✅ สมัครงานสำเร็จ!",
            description=f"อาชีพของคุณตอนนี้คือ **{self.job_name}**\nทำงานให้ตรงสายเพื่อเพิ่มทักษะ!",
            color=discord.Color.green()
        )
        await interaction.response.send_message(embed=embed)

class JobSelectView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=60)
        for j in JOBS:
            self.add_item(JobButton(j))

class JobButton(discord.ui.Button):
    def __init__(self, job_name: str):
        super().__init__(label=job_name, style=discord.ButtonStyle.primary)
        self.job_name = job_name

    async def callback(self, interaction: discord.Interaction):
        await interaction.response.send_modal(JobModal(self.job_name))

@tree.command(name="สมัครงาน", description="สมัครอาชีพของคุณ")
async def cmd_apply_job(interaction: discord.Interaction):
    embed = discord.Embed(title="💼 เลือกอาชีพ", description="กดปุ่มเพื่อสมัครอาชีพที่ต้องการ", color=discord.Color.blue())
    for j in JOBS:
        embed.add_field(name=j, value="กดปุ่มด้านล่าง", inline=True)
    await interaction.response.send_message(embed=embed, view=JobSelectView(), ephemeral=True)

# ============================================================
# ระบบเกม — /สถานะ
# ============================================================
@tree.command(name="สถานะ", description="ดูสถานะของคุณ")
async def cmd_status(interaction: discord.Interaction):
    u = get_user(interaction.user.id, interaction.guild.id)
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute("SELECT title_name FROM user_titles WHERE user_id = ?", (interaction.user.id,))
    titles_owned = [r[0] for r in c.fetchall()]
    conn.close()
    embed = discord.Embed(title=f"📊 สถานะ {interaction.user.display_name}", color=discord.Color.blue())
    embed.set_thumbnail(url=interaction.user.display_avatar.url)
    embed.add_field(name="💰 เงินสด", value=f"{u['cash']:,} coins", inline=True)
    embed.add_field(name="🏦 ธนาคาร", value=f"{u['bank']:,} coins", inline=True)
    embed.add_field(name="⭐ Level", value=f"Lv.{u['level']} ({u['exp']}/{u['level']*100} EXP)", inline=True)
    embed.add_field(name="❤️ HP", value=f"{u['hp']}/{u['max_hp']}", inline=True)
    embed.add_field(name="⚔️ ดาเมจ", value=f"{u['damage']}", inline=True)
    embed.add_field(name="💼 อาชีพ", value=f"{u['job'] or 'ว่างงาน'} (Lv.{u['job_level']})", inline=True)
    embed.add_field(name="🎖️ ฉายา", value=u["nickname"] or "ไม่มีฉายา", inline=True)
    embed.add_field(name="📦 ฉายาที่มี", value=", ".join(titles_owned) if titles_owned else "ไม่มี", inline=True)
    await interaction.response.send_message(embed=embed)

# ============================================================
# ระบบเกม — /เปลี่ยนฉายา
# ============================================================
@tree.command(name="เปลี่ยนฉายา", description="เปลี่ยนฉายาที่ใช้งาน")
async def cmd_change_title(interaction: discord.Interaction):
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute("SELECT ut.title_name, t.bonus_hp, t.bonus_exp, t.bonus_damage, t.bonus_drop, t.bonus_sell FROM user_titles ut LEFT JOIN titles t ON ut.title_name = t.name WHERE ut.user_id = ?", (interaction.user.id,))
    rows = c.fetchall()
    conn.close()
    if not rows:
        await interaction.response.send_message("❌ คุณยังไม่มีฉายา", ephemeral=True)
        return
    embed = discord.Embed(title="🎖️ เลือกฉายา", color=discord.Color.purple())
    view = discord.ui.View(timeout=60)
    for row in rows:
        tname = row[0]
        bonuses = []
        if row[1]: bonuses.append(f"+{row[1]} HP")
        if row[2] and row[2] != 1.0: bonuses.append(f"EXP x{row[2]}")
        if row[3]: bonuses.append(f"+{row[3]} DMG")
        bonus_str = ", ".join(bonuses) if bonuses else "ไม่มีโบนัส"
        embed.add_field(name=tname, value=bonus_str, inline=True)
        btn = discord.ui.Button(label=tname, style=discord.ButtonStyle.primary)
        async def make_cb(t=tname):
            async def cb(inter: discord.Interaction):
                set_user(inter.user.id, nickname=t)
                await inter.response.edit_message(content=f"✅ เปลี่ยนฉายาเป็น **{t}** แล้ว", embed=None, view=None)
            return cb
        btn.callback = await make_cb()
        view.add_item(btn)
    await interaction.response.send_message(embed=embed, view=view, ephemeral=True)

# ============================================================
# คำสั่งแอดมิน — /สร้างของ
# ============================================================
def admin_only():
    async def predicate(interaction: discord.Interaction) -> bool:
        return is_owner(interaction.user) or interaction.user.guild_permissions.administrator
    return app_commands.check(predicate)

class CreateItemModal(discord.ui.Modal, title="🔨 สร้างไอเทม"):
    item_name = discord.ui.TextInput(label="ชื่อไอเทม", placeholder="ใส่ชื่อไอเทม")
    item_price = discord.ui.TextInput(label="ราคา (coins)", placeholder="เช่น 500")
    item_damage = discord.ui.TextInput(label="ดาเมจ (ถ้าเป็นอาวุธ ใส่ 0-1000000)", default="0")
    item_desc = discord.ui.TextInput(label="คำอธิบาย", required=False, placeholder="อธิบายไอเทม...")

    def __init__(self, item_type: str):
        super().__init__()
        self.item_type = item_type

    async def on_submit(self, interaction: discord.Interaction):
        try:
            price = int(self.item_price.value)
            dmg = int(self.item_damage.value)
        except ValueError:
            await interaction.response.send_message("❌ ราคาและดาเมจต้องเป็นตัวเลข", ephemeral=True)
            return
        conn = sqlite3.connect(DB_FILE)
        c = conn.cursor()
        try:
            c.execute("INSERT INTO items (name, item_type, price, damage, description) VALUES (?,?,?,?,?)",
                      (self.item_name.value, self.item_type, price, dmg, self.item_desc.value or ""))
            conn.commit()
        except sqlite3.IntegrityError:
            conn.close()
            await interaction.response.send_message(f"❌ ไอเทม '{self.item_name.value}' มีอยู่แล้ว", ephemeral=True)
            return
        conn.close()
        await interaction.response.send_message(f"✅ สร้างไอเทม **{self.item_name.value}** ({self.item_type}) ราคา {price:,} coins สำเร็จ!")

class CreateItemTypeView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=60)

    @discord.ui.button(label="⚔️ อาวุธ", style=discord.ButtonStyle.danger)
    async def weapon(self, interaction: discord.Interaction, btn: discord.ui.Button):
        await interaction.response.send_modal(CreateItemModal("weapon"))

    @discord.ui.button(label="🔧 ไอเทมคราฟ", style=discord.ButtonStyle.secondary)
    async def craft(self, interaction: discord.Interaction, btn: discord.ui.Button):
        await interaction.response.send_modal(CreateItemModal("craft"))

    @discord.ui.button(label="📦 ไอเทมธรรมดา", style=discord.ButtonStyle.primary)
    async def normal(self, interaction: discord.Interaction, btn: discord.ui.Button):
        await interaction.response.send_modal(CreateItemModal("normal"))

@tree.command(name="สร้างของ", description="[แอดมิน] สร้างไอเทมใหม่")
@admin_only()
async def cmd_create_item(interaction: discord.Interaction):
    await interaction.response.send_message("🔨 เลือกประเภทไอเทม:", view=CreateItemTypeView(), ephemeral=True)

# ============================================================
# คำสั่งแอดมิน — /สร้างบอส
# ============================================================
class CreateBossModal(discord.ui.Modal, title="👿 สร้างบอส"):
    boss_name = discord.ui.TextInput(label="ชื่อบอส")
    boss_hp = discord.ui.TextInput(label="เลือดบอส", placeholder="เช่น 10000")
    drop_items = discord.ui.TextInput(label="ของดรอป (ชื่อ:เปอร์เซ็นต์ คั่นด้วย ,)", placeholder="เนื้อหมูดิบ:50,เนื้อวัวดิบ:20", required=False)

    async def on_submit(self, interaction: discord.Interaction):
        try:
            hp = int(self.boss_hp.value)
        except ValueError:
            await interaction.response.send_message("❌ เลือดต้องเป็นตัวเลข", ephemeral=True)
            return
        conn = sqlite3.connect(DB_FILE)
        c = conn.cursor()
        c.execute("UPDATE boss SET name=?, hp=?, max_hp=?, is_active=1, drop_items=? WHERE id=1",
                  (self.boss_name.value, hp, hp, self.drop_items.value or ""))
        conn.commit()
        conn.close()
        await interaction.response.send_message(f"👿 บอส **{self.boss_name.value}** ถูกสร้างแล้ว! HP: **{hp:,}**")

@tree.command(name="สร้างบอส", description="[แอดมิน] สร้างบอสใหม่")
@admin_only()
async def cmd_create_boss(interaction: discord.Interaction):
    await interaction.response.send_modal(CreateBossModal())

# ============================================================
# คำสั่งแอดมิน — /สร้างฉายา
# ============================================================
class CreateTitleModal(discord.ui.Modal, title="🎖️ สร้างฉายา"):
    title_name = discord.ui.TextInput(label="ชื่อฉายา")
    bonus_hp = discord.ui.TextInput(label="โบนัส HP (ตัวเลข)", default="0")
    bonus_exp = discord.ui.TextInput(label="โบนัส EXP (ตัวคูณ เช่น 1.5)", default="1.0")
    bonus_damage = discord.ui.TextInput(label="โบนัสดาเมจ (ตัวเลข)", default="0")
    bonus_drop = discord.ui.TextInput(label="โบนัสดรอปของ (ตัวคูณ เช่น 1.2)", default="1.0")

    async def on_submit(self, interaction: discord.Interaction):
        try:
            conn = sqlite3.connect(DB_FILE)
            c = conn.cursor()
            c.execute("INSERT OR REPLACE INTO titles (name, bonus_hp, bonus_exp, bonus_damage, bonus_drop) VALUES (?,?,?,?,?)",
                      (self.title_name.value, int(self.bonus_hp.value), float(self.bonus_exp.value),
                       int(self.bonus_damage.value), float(self.bonus_drop.value)))
            conn.commit()
            conn.close()
            await interaction.response.send_message(f"✅ สร้างฉายา **{self.title_name.value}** สำเร็จ!")
        except Exception as e:
            await interaction.response.send_message(f"❌ เกิดข้อผิดพลาด: {e}", ephemeral=True)

@tree.command(name="สร้างฉายา", description="[แอดมิน] สร้างฉายาใหม่")
@admin_only()
async def cmd_create_title(interaction: discord.Interaction):
    await interaction.response.send_modal(CreateTitleModal())

# ============================================================
# คำสั่งแอดมิน — /สร้างstatus (เฉพาะ owner เท่านั้น)
# ============================================================
class CreateStatusModal(discord.ui.Modal, title="📊 ตั้งค่า Status"):
    stat_value = discord.ui.TextInput(label="ค่า (1-1000000)", placeholder="เช่น 1000")

    def __init__(self, target_id: int, stat_type: str):
        super().__init__()
        self.target_id = target_id
        self.stat_type = stat_type

    async def on_submit(self, interaction: discord.Interaction):
        try:
            val = int(self.stat_value.value)
            if val < 1 or val > 1000000:
                raise ValueError()
        except ValueError:
            await interaction.response.send_message("❌ ค่าต้องอยู่ระหว่าง 1-1000000", ephemeral=True)
            return
        set_user(self.target_id, **{self.stat_type: val})
        member = interaction.guild.get_member(self.target_id)
        name = member.display_name if member else f"ID:{self.target_id}"
        await interaction.response.send_message(f"✅ ตั้งค่า **{self.stat_type}** ของ **{name}** เป็น **{val:,}** แล้ว")

class StatTypeView(discord.ui.View):
    STATS = [("HP สูงสุด","max_hp"),("ดาเมจ","damage"),("เงินสด","cash"),("ธนาคาร","bank"),("EXP","exp"),("Level","level")]

    def __init__(self, target_id: int):
        super().__init__(timeout=60)
        self.target_id = target_id
        for label, key in self.STATS:
            btn = discord.ui.Button(label=label, style=discord.ButtonStyle.primary)
            async def make_cb(k=key, t=target_id):
                async def cb(interaction: discord.Interaction):
                    await interaction.response.send_modal(CreateStatusModal(t, k))
                return cb
            btn.callback = await self._make_callback(key, target_id)
            self.add_item(btn)

    async def _make_callback(self, stat_key: str, target_id: int):
        async def cb(interaction: discord.Interaction):
            await interaction.response.send_modal(CreateStatusModal(target_id, stat_key))
        return cb

@tree.command(name="สร้างstatus", description="[เฉพาะ owner] ตั้งค่า status ผู้เล่น")
@app_commands.describe(member="ผู้เล่นที่ต้องการแก้ไข")
async def cmd_create_status(interaction: discord.Interaction, member: discord.Member):
    if not is_owner(interaction.user):
        await interaction.response.send_message("❌ คำสั่งนี้ใช้ได้เฉพาะ owner เท่านั้น", ephemeral=True)
        return
    get_user(member.id, interaction.guild.id)
    view = StatTypeView(member.id)
    await interaction.response.send_message(f"📊 เลือก stat ที่ต้องการแก้ไขให้ **{member.display_name}**:", view=view, ephemeral=True)

# ============================================================
# คำสั่งแอดมิน — /ให้ฉายา
# ============================================================
@tree.command(name="ให้ฉายา", description="[แอดมิน] มอบฉายาให้ผู้เล่น")
@app_commands.describe(member="ผู้เล่น", title_name="ชื่อฉายา")
@admin_only()
async def cmd_give_title(interaction: discord.Interaction, member: discord.Member, title_name: str):
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute("SELECT name FROM titles WHERE name = ?", (title_name,))
    if not c.fetchone():
        conn.close()
        await interaction.response.send_message(f"❌ ไม่พบฉายา '{title_name}'", ephemeral=True)
        return
    try:
        c.execute("INSERT INTO user_titles (user_id, title_name) VALUES (?,?)", (member.id, title_name))
        conn.commit()
    except sqlite3.IntegrityError:
        conn.close()
        await interaction.response.send_message("❌ ผู้เล่นมีฉายานี้อยู่แล้ว", ephemeral=True)
        return
    conn.close()
    await interaction.response.send_message(f"✅ มอบฉายา **{title_name}** ให้ **{member.display_name}** แล้ว!")

# ============================================================
# ระบบบอส — /โจมตีบอส (real-time co-op + leaderboard)
# ============================================================
# เก็บ damage log ของแต่ละ guild ในหน่วยความจำ: {guild_id: {user_id: total_damage}}
boss_damage_log: dict[int, dict[int, int]] = {}

def get_boss(guild_id: int):
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute("SELECT name, hp, max_hp, is_active, drop_items FROM boss WHERE id = 1")
    row = c.fetchone()
    conn.close()
    if not row:
        return None
    return {"name": row[0], "hp": row[1], "max_hp": row[2], "is_active": row[3], "drop_items": row[4]}

def set_boss(hp: int, is_active: int):
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute("UPDATE boss SET hp = ?, is_active = ? WHERE id = 1", (hp, is_active))
    conn.commit()
    conn.close()

def hp_bar(current: int, maximum: int, length: int = 20) -> str:
    if maximum == 0:
        return "▓" * length
    filled = int((current / maximum) * length)
    return "🟥" * filled + "⬛" * (length - filled)

class BossAttackView(discord.ui.View):
    def __init__(self, guild_id: int):
        super().__init__(timeout=None)
        self.guild_id = guild_id

    @discord.ui.button(label="⚔️ โจมตี!", style=discord.ButtonStyle.danger, custom_id="boss_attack_btn")
    async def attack(self, interaction: discord.Interaction, btn: discord.ui.Button):
        boss = get_boss(self.guild_id)
        if not boss or not boss["is_active"]:
            await interaction.response.send_message("❌ บอสไม่ได้อยู่แล้ว!", ephemeral=True)
            return

        u = get_user(interaction.user.id, self.guild_id)
        raw_dmg = random.randint(u["damage"], u["damage"] * 2)

        # โบนัสฉายา
        title_bonus_dmg = 0
        if u["nickname"]:
            conn = sqlite3.connect(DB_FILE)
            c = conn.cursor()
            c.execute("SELECT bonus_damage FROM titles WHERE name = ?", (u["nickname"],))
            row = c.fetchone()
            conn.close()
            if row:
                title_bonus_dmg = row[0]
        total_dmg = raw_dmg + title_bonus_dmg

        new_hp = max(0, boss["hp"] - total_dmg)

        # บันทึก damage log
        if self.guild_id not in boss_damage_log:
            boss_damage_log[self.guild_id] = {}
        boss_damage_log[self.guild_id][interaction.user.id] = (
            boss_damage_log[self.guild_id].get(interaction.user.id, 0) + total_dmg
        )

        if new_hp <= 0:
            set_boss(0, 0)
            # แจกรางวัลตาม % ดาเมจที่ทำ
            log = boss_damage_log.pop(self.guild_id, {})
            total_dealt = sum(log.values()) or 1
            rewards = []
            for uid, dmg in sorted(log.items(), key=lambda x: -x[1]):
                ratio = dmg / total_dealt
                reward = int(boss["max_hp"] * ratio * 0.5)
                pu = get_user(uid, self.guild_id)
                set_user(uid, cash=pu["cash"] + reward)
                m = interaction.guild.get_member(uid)
                name = m.display_name if m else f"ID:{uid}"
                rewards.append((name, dmg, reward))

            embed = discord.Embed(
                title=f"💥 บอส **{boss['name']}** ถูกสังหารแล้ว!",
                color=discord.Color.gold()
            )
            board = ""
            medals = ["🥇", "🥈", "🥉"]
            for i, (name, dmg, rew) in enumerate(rewards[:10]):
                medal = medals[i] if i < 3 else f"#{i+1}"
                board += f"{medal} **{name}** — {dmg:,} dmg → +{rew:,} coins\n"
            embed.add_field(name="🏆 ผลรางวัลตาม % ดาเมจ", value=board or "-", inline=False)

            # ของดรอป
            if boss["drop_items"]:
                drop_lines = []
                for entry in boss["drop_items"].split(","):
                    if ":" not in entry:
                        continue
                    item_name, pct_str = entry.strip().split(":", 1)
                    pct = float(pct_str)
                    for uid, dmg in log.items():
                        ratio = dmg / total_dealt
                        if random.random() < (pct / 100) * (1 + ratio):
                            conn = sqlite3.connect(DB_FILE)
                            c = conn.cursor()
                            c.execute("SELECT id, quantity FROM inventory WHERE user_id = ? AND item_name = ?", (uid, item_name.strip()))
                            ex = c.fetchone()
                            if ex:
                                c.execute("UPDATE inventory SET quantity = ? WHERE id = ?", (ex[1] + 1, ex[0]))
                            else:
                                c.execute("INSERT INTO inventory (user_id, item_name, quantity) VALUES (?,?,1)", (uid, item_name.strip()))
                            conn.commit()
                            conn.close()
                            m = interaction.guild.get_member(uid)
                            n = m.display_name if m else f"ID:{uid}"
                            drop_lines.append(f"📦 **{n}** ได้รับ **{item_name.strip()}**!")
                if drop_lines:
                    embed.add_field(name="🎁 ของดรอป", value="\n".join(drop_lines[:10]), inline=False)

            await interaction.response.edit_message(embed=embed, view=None)
            await interaction.channel.send(embed=embed)
        else:
            set_boss(new_hp, 1)
            boss_refresh = get_boss(self.guild_id)
            embed = discord.Embed(
                title=f"👿 บอส: {boss['name']}",
                color=discord.Color.red()
            )
            embed.add_field(
                name="❤️ เลือดบอส",
                value=f"{hp_bar(new_hp, boss['max_hp'])}\n**{new_hp:,} / {boss['max_hp']:,}**",
                inline=False
            )
            # Leaderboard live
            log = boss_damage_log.get(self.guild_id, {})
            if log:
                top = sorted(log.items(), key=lambda x: -x[1])[:5]
                board = ""
                for i, (uid, dmg) in enumerate(top):
                    m = interaction.guild.get_member(uid)
                    n = m.display_name if m else f"ID:{uid}"
                    board += f"{'🥇🥈🥉'[i] if i < 3 else f'#{i+1}'} {n} — {dmg:,} dmg\n"
                embed.add_field(name="🏆 Top Damage (ตอนนี้)", value=board, inline=False)
            embed.add_field(
                name="⚔️ คุณโจมตี",
                value=f"**{interaction.user.display_name}** ทำดาเมจ **{total_dmg:,}**",
                inline=False
            )
            await interaction.response.edit_message(embed=embed, view=self)

    @discord.ui.button(label="📊 Leaderboard", style=discord.ButtonStyle.secondary, custom_id="boss_leaderboard_btn")
    async def leaderboard(self, interaction: discord.Interaction, btn: discord.ui.Button):
        log = boss_damage_log.get(self.guild_id, {})
        if not log:
            await interaction.response.send_message("📊 ยังไม่มีใครโจมตีบอสเลย", ephemeral=True)
            return
        top = sorted(log.items(), key=lambda x: -x[1])[:10]
        embed = discord.Embed(title="🏆 Leaderboard ดาเมจบอส", color=discord.Color.gold())
        medals = ["🥇", "🥈", "🥉"]
        board = ""
        for i, (uid, dmg) in enumerate(top):
            m = interaction.guild.get_member(uid)
            n = m.display_name if m else f"ID:{uid}"
            board += f"{medals[i] if i < 3 else f'#{i+1}'} **{n}** — {dmg:,} dmg\n"
        embed.description = board
        await interaction.response.send_message(embed=embed, ephemeral=True)

@tree.command(name="โจมตีบอส", description="โจมตีบอสร่วมกับคนอื่น!")
async def cmd_attack_boss(interaction: discord.Interaction):
    boss = get_boss(interaction.guild.id)
    if not boss or not boss["is_active"]:
        await interaction.response.send_message("❌ ไม่มีบอสในขณะนี้ รอแอดมิน `/สร้างบอส` ก่อน", ephemeral=True)
        return
    embed = discord.Embed(
        title=f"👿 บอส: {boss['name']}",
        description="กดปุ่ม **⚔️ โจมตี!** เพื่อร่วมสู้กับผู้เล่นคนอื่น!\nผู้เล่นที่ทำดาเมจมากได้รางวัลมากกว่า",
        color=discord.Color.red()
    )
    embed.add_field(
        name="❤️ เลือดบอส",
        value=f"{hp_bar(boss['hp'], boss['max_hp'])}\n**{boss['hp']:,} / {boss['max_hp']:,}**",
        inline=False
    )
    view = BossAttackView(interaction.guild.id)
    await interaction.response.send_message(embed=embed, view=view)

@tree.command(name="leaderboard", description="ดูอันดับผู้เล่นที่รวยที่สุด")
async def cmd_leaderboard(interaction: discord.Interaction):
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute("SELECT user_id, cash+bank as total FROM users ORDER BY total DESC LIMIT 10")
    rows = c.fetchall()
    conn.close()
    if not rows:
        await interaction.response.send_message("📊 ยังไม่มีข้อมูล", ephemeral=True)
        return
    embed = discord.Embed(title="💰 Leaderboard ผู้เล่นที่รวยที่สุด", color=discord.Color.gold())
    medals = ["🥇", "🥈", "🥉"]
    board = ""
    for i, (uid, total) in enumerate(rows):
        m = interaction.guild.get_member(uid)
        name = m.display_name if m else f"ID:{uid}"
        board += f"{medals[i] if i < 3 else f'#{i+1}'} **{name}** — {total:,} coins\n"
    embed.description = board
    await interaction.response.send_message(embed=embed)

# ============================================================
# /help — คู่มือคำสั่งทั้งหมด
# ============================================================
USER_COMMANDS = [
    ("🎮 **คำสั่งเกม**", [
        ("`/job`", "ทำงานรับเงิน + EXP (cooldown 30 วิ)"),
        ("`/slot <จำนวน>`", "ปั่นสล็อตเดิมพัน"),
        ("`/หวย`", "ซื้อล็อตเตอรี่ 100 coins (ออกทุก 1 ชม.)"),
        ("`/ตรวจล็อตเตอรี่`", "ตรวจผลสลาก 5 รางวัล"),
        ("`/เลี้ยงหมู`", "รับเงินน้อย cooldown 10 วิ"),
        ("`/งานสังหาร`", "ฆ่าหมู/ไก่/วัว รับวัตถุดิบ"),
        ("`/แปรรูป`", "แปรรูปวัตถุดิบรอ 30 วิ ขายได้ราคาดีกว่า"),
        ("`/โจมตีบอส`", "ร่วมโจมตีบอสกับผู้เล่นทุกคน (รางวัลตาม % ดาเมจ)"),
    ]),
    ("🏪 **ร้านค้า & ตลาด**", [
        ("`/ซื้อของ`", "เปิดร้านค้าดูรายการ"),
        ("`/ซื้อ <ชื่อ> [จำนวน]`", "ซื้อไอเทมจากร้านค้า"),
        ("`/ดูของในกระเป๋า`", "ดู inventory"),
        ("`/ดูราคาตลาดโลก`", "ราคาเปลี่ยนทุก 5 นาที"),
        ("`/ขายของ <ชื่อ> <จำนวน> <ราคา>`", "ลงขายในตลาด (ได้เงินทันที)"),
        ("`/ตลาด`", "ดูรายการขายทั้งหมด"),
        ("`/ซื้อตลาด <id>`", "ซื้อของจากตลาด"),
    ]),
    ("📊 **สถานะ & ฉายา**", [
        ("`/สถานะ`", "ดู HP / EXP / เงิน / อาชีพ / ฉายา"),
        ("`/สมัครงาน`", "เลือกอาชีพ 6 สาย"),
        ("`/เปลี่ยนฉายา`", "เปลี่ยนฉายาที่ใช้งาน"),
        ("`/leaderboard`", "อันดับผู้เล่นที่รวยที่สุด"),
    ]),
]

ADMIN_COMMANDS = [
    ("🛡️ **ป้องกันเซิร์ฟเวอร์**", [
        ("`/setup`", "เปิดล็อคเซิร์ฟเวอร์ 6 ข้อ + Slowmode 30 วิ"),
        ("`/protection_off`", "ปิดระบบป้องกัน"),
        ("`/permission @คน`", "กำหนดสิ่งที่คนนั้นทำได้แม้ล็อคอยู่"),
    ]),
    ("👑 **คำสั่งแอดมิน**", [
        ("`/สร้างของ`", "สร้างอาวุธ / ไอเทมคราฟ / ไอเทมธรรมดา"),
        ("`/สร้างบอส`", "สร้างบอสพร้อมกำหนด HP และของดรอป"),
        ("`/สร้างฉายา`", "สร้างฉายาพร้อมโบนัส HP/EXP/ดาเมจ/ดรอป"),
        ("`/ให้ฉายา @คน <ฉายา>`", "มอบฉายาให้ผู้เล่น"),
        ("`/สร้างstatus @คน`", "⚠️ เฉพาะ owner — ปรับ stat ผู้เล่น 1-1,000,000"),
    ]),
]

class HelpView(discord.ui.View):
    def __init__(self, is_admin: bool):
        super().__init__(timeout=120)
        self.is_admin = is_admin
        self.page = 0
        self.pages = self._build_pages()

    def _build_pages(self) -> list[discord.Embed]:
        pages = []
        all_sections = list(USER_COMMANDS)
        if self.is_admin:
            all_sections += ADMIN_COMMANDS

        # แบ่ง 2 section ต่อหน้า
        for i in range(0, len(all_sections), 2):
            chunk = all_sections[i:i+2]
            embed = discord.Embed(
                title="📖 คู่มือบอท",
                color=discord.Color.blurple()
            )
            if self.is_admin:
                embed.set_footer(text=f"หน้า {i//2 + 1}/{(len(all_sections)+1)//2} • โหมดแอดมิน 👑")
            else:
                embed.set_footer(text=f"หน้า {i//2 + 1}/{(len(all_sections)+1)//2}")
            for section_title, cmds in chunk:
                lines = "\n".join(f"{cmd} — {desc}" for cmd, desc in cmds)
                embed.add_field(name=section_title, value=lines, inline=False)
            pages.append(embed)
        return pages

    def _current_embed(self) -> discord.Embed:
        return self.pages[self.page]

    def _update_buttons(self):
        self.prev_btn.disabled = self.page == 0
        self.next_btn.disabled = self.page >= len(self.pages) - 1

    @discord.ui.button(label="◀️ ก่อนหน้า", style=discord.ButtonStyle.secondary, disabled=True)
    async def prev_btn(self, interaction: discord.Interaction, btn: discord.ui.Button):
        self.page -= 1
        self._update_buttons()
        await interaction.response.edit_message(embed=self._current_embed(), view=self)

    @discord.ui.button(label="▶️ ถัดไป", style=discord.ButtonStyle.secondary)
    async def next_btn(self, interaction: discord.Interaction, btn: discord.ui.Button):
        self.page += 1
        self._update_buttons()
        await interaction.response.edit_message(embed=self._current_embed(), view=self)

@tree.command(name="help", description="ดูคำสั่งทั้งหมดของบอท")
async def cmd_help(interaction: discord.Interaction):
    is_admin = (
        interaction.user.guild_permissions.administrator
        or is_owner(interaction.user)
    )
    view = HelpView(is_admin)
    view._update_buttons()
    await interaction.response.send_message(
        embed=view._current_embed(),
        view=view,
        ephemeral=True
    )

# ============================================================
# Error Handling
# ============================================================
@tree.error
async def on_app_command_error(interaction: discord.Interaction, error: app_commands.AppCommandError):
    if isinstance(error, app_commands.MissingPermissions):
        await interaction.response.send_message("❌ คุณไม่มีสิทธิ์ใช้คำสั่งนี้", ephemeral=True)
    elif isinstance(error, app_commands.CheckFailure):
        await interaction.response.send_message("❌ คุณไม่มีสิทธิ์ใช้คำสั่งนี้", ephemeral=True)
    else:
        await interaction.response.send_message(f"❌ เกิดข้อผิดพลาด: {str(error)[:200]}", ephemeral=True)
        print(f"[ERROR] {error}")

# ============================================================
# Run Bot
# ============================================================
if __name__ == "__main__":
    init_db()
    bot.run(TOKEN)
