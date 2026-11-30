CREATE TABLE character_pet_moves (
    pet_instance_id INTEGER NOT NULL REFERENCES character_pets(pet_instance_id) ON DELETE CASCADE,
    move_id TEXT NOT NULL CHECK (length(move_id) > 0),
    PRIMARY KEY (pet_instance_id, move_id)
);
