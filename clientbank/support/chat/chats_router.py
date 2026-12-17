from fastapi import APIRouter

router = APIRouter(prefix='/chats', tags=['Чаты'])

# TODO •	создать чат
# •	отправить сообщение
# •	получить историю сообщений

@router.post("/new_chat")
async def create_new_chat(

):
    ...


