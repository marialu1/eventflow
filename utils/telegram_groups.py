"""
Telegram Group Management for Planner-Vendor Collaboration

Automatically creates Telegram groups when a planner books a vendor.
Caroline bot joins as silent observer, reading messages and updating the database.
"""
import logging
from backend.database import SessionLocal
from backend import models
from datetime import datetime

logger = logging.getLogger(__name__)

# Check if Telegram dependencies are available
try:
    from telegram import Bot
    from telegram.error import TelegramError
    TELEGRAM_AVAILABLE = True
except ImportError:
    TELEGRAM_AVAILABLE = False
    logger.warning("python-telegram-bot not installed - Telegram group features disabled")


async def create_collaboration_group(event_id: int, vendor_id: int, planner_id: int, bot_token: str):
    """
    Create a Telegram group for Planner-Vendor collaboration.
    
    Args:
        event_id: ID of the event
        vendor_id: ID of the vendor being booked
        planner_id: ID of the planner
        bot_token: Telegram bot token
        
    Returns:
        TelegramGroup object or None if failed
    """
    if not TELEGRAM_AVAILABLE:
        logger.error("Cannot create Telegram group - python-telegram-bot not installed")
        return None
    
    db = SessionLocal()
    
    try:
        # Get event, vendor, and planner info
        event = db.query(models.Event).filter(models.Event.id == event_id).first()
        vendor = db.query(models.Vendor).filter(models.Vendor.id == vendor_id).first()
        planner = db.query(models.Planner).filter(models.Planner.id == planner_id).first()
        
        if not event or not vendor or not planner:
            logger.error(f"Missing data: event={event}, vendor={vendor}, planner={planner}")
            return None
        
        # Create group name
        group_name = f" {event.name} - {vendor.business_name}"
        
        # Initialize bot
        bot = Bot(token=bot_token)
        
        # Create the group (group chat)
        # Note: Bot must have permission to create groups
        # This might require the bot to be in contact with at least one member first
        chat = await bot.create_group(
            title=group_name,
            description=f"Collaboration for event: {event.name}\nVendor: {vendor.business_name}"
        )
        
        telegram_group_id = str(chat.id)
        
        # Generate invite link
        invite_link_obj = await bot.export_chat_invite_link(telegram_group_id)
        invite_link = str(invite_link_obj)
        
        # Save to database
        telegram_group = models.TelegramGroup(
            event_id=event_id,
            vendor_booking_id=None,  # TODO: Pass booking ID if available
            telegram_group_id=telegram_group_id,
            group_name=group_name,
            invite_link=invite_link,
            is_active=True,
            message_count=0
        )
        db.add(telegram_group)
        db.commit()
        db.refresh(telegram_group)
        
        # Add members to tracking
        # Planner
        planner_member = models.TelegramGroupMember(
            telegram_group_id=telegram_group.id,
            user_type="planner",
            planner_id=planner_id,
            name=planner.name,
            telegram_username=planner.telegram_username,
            telegram_user_id=planner.telegram_chat_id,
            is_active=True
        )
        db.add(planner_member)
        
        # Vendor
        vendor_member = models.TelegramGroupMember(
            telegram_group_id=telegram_group.id,
            user_type="vendor",
            vendor_id=vendor_id,
            name=vendor.business_name,
            telegram_username=vendor.telegram_username if hasattr(vendor, 'telegram_username') else None,
            telegram_user_id=vendor.telegram_user_id if hasattr(vendor, 'telegram_user_id') else None,
            is_active=True
        )
        db.add(vendor_member)
        
        # Caroline Bot
        bot_info = await bot.get_me()
        bot_member = models.TelegramGroupMember(
            telegram_group_id=telegram_group.id,
            user_type="bot",
            name="Caroline AI Assistant",
            telegram_username=bot_info.username,
            telegram_user_id=str(bot_info.id),
            is_active=True
        )
        db.add(bot_member)
        
        db.commit()
        
        logger.info(f"Created Telegram group: {group_name} (ID: {telegram_group_id})")
        logger.info(f"Invite link: {invite_link}")
        
        return telegram_group
        
    except TelegramError as e:
        logger.error(f"Telegram API error creating group: {e}")
        db.rollback()
        return None
    except Exception as e:
        logger.error(f"Error creating Telegram group: {e}")
        db.rollback()
        return None
    finally:
        db.close()


async def send_invite_to_group(chat_id: str, group_name: str, invite_link: str, bot_token: str):
    """
    Send group invite link to a user via private message.
    
    Args:
        chat_id: Telegram chat ID of the user
        group_name: Name of the group
        invite_link: Invite link to the group
        bot_token: Telegram bot token
    """
    if not TELEGRAM_AVAILABLE:
        return False
    
    try:
        bot = Bot(token=bot_token)
        
        message = f"""
 **Nova Colaboração!**

Foste adicionado ao grupo:
**{group_name}**

Junta-te aqui: {invite_link}

 Usa este grupo para coordenar todos os detalhes do evento com o planner/vendor!
 A Caroline estará presente para ajudar e atualizar automaticamente o sistema.
        """
        
        await bot.send_message(
            chat_id=chat_id,
            text=message,
            parse_mode="Markdown"
        )
        
        logger.info(f"Sent invite to {chat_id} for group {group_name}")
        return True
        
    except TelegramError as e:
        logger.error(f"Error sending invite to {chat_id}: {e}")
        return False


def get_group_by_event_and_vendor(event_id: int, vendor_id: int):
    """
    Get existing Telegram group for event-vendor pair.
    
    Returns:
        TelegramGroup or None
    """
    db = SessionLocal()
    try:
        group = db.query(models.TelegramGroup).filter(
            models.TelegramGroup.event_id == event_id,
            models.TelegramGroup.is_active == True
        ).join(
            models.TelegramGroupMember
        ).filter(
            models.TelegramGroupMember.vendor_id == vendor_id
        ).first()
        
        return group
    finally:
        db.close()


async def update_group_message_count(telegram_group_id: str, increment: int = 1):
    """
    Update message count for a Telegram group.
    
    Args:
        telegram_group_id: Telegram chat ID (not DB id)
        increment: Number of messages to add
    """
    db = SessionLocal()
    try:
        group = db.query(models.TelegramGroup).filter(
            models.TelegramGroup.telegram_group_id == telegram_group_id
        ).first()
        
        if group:
            group.message_count += increment
            group.updated_at = datetime.utcnow()
            db.commit()
            
    except Exception as e:
        logger.error(f"Error updating group message count: {e}")
        db.rollback()
    finally:
        db.close()
