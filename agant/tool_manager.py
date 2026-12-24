from tools import (
    generate_password,
    calc_age,
    read_txt_files
)



def excute_tool(user_prompt)-> bool:
    if 'password' in user_prompt.lower():
        return generate_password()
    else:
        return None
    