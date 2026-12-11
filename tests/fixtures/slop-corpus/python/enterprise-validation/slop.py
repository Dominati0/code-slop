class UserValidationManager:
    def __init__(self, user):
        self.user = user

    def validate(self):
        is_valid = False
        if self.user is not None:
            if isinstance(self.user, dict):
                if "email" in self.user:
                    if self.user["email"] is not None:
                        if "@" in self.user["email"]:
                            is_valid = True
                        else:
                            is_valid = False
                    else:
                        is_valid = False
                else:
                    is_valid = False
            else:
                is_valid = False
        else:
            is_valid = False
        if is_valid == True:
            return True
        else:
            return False
