import pygame
import random
import sys
import os

# --- 1. 기본 설정 및 상수 ---
pygame.init()

SCREEN_WIDTH = 480
SCREEN_HEIGHT = 800
FOOTER_HEIGHT = 60
GROUND_Y = SCREEN_HEIGHT - FOOTER_HEIGHT - 10

WHITE = (255, 255, 255)
BLACK = (0, 0, 0)
# (이미지를 사용하므로 RED, GREEN 등 색상 상수는 장애물/아이템에만 사용됨)
GREEN = (0, 150, 0) 
BLUE = (0, 0, 255)  
GOLD = (255, 215, 0) 
PURPLE = (128, 0, 128) # 쉴드 '사각형'용 (이미지 기반에선 불필요)
FOOTER_BG = (238, 238, 238)

FPS = 60
BASE_GAME_SPEED = 5
GRAVITY = 0.8
JUMP_STRENGTH = -16
SHIELD_DURATION = 5000 
PLAYER_SPEED = 6
BULLET_SPEED = 14
SHOOT_COOLDOWN_MS = 250
SHIELD_COOLDOWN_MS = 10000

screen = pygame.display.set_mode((SCREEN_WIDTH, SCREEN_HEIGHT))
pygame.display.set_caption("장애물 피하기 © 20404 문준성")
clock = pygame.time.Clock()

def asset_path(filename):
    """PyInstaller(onefile)에서도 동작하도록 리소스 실제 경로를 반환합니다."""
    base_dir = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base_dir, filename)

def load_korean_font(size):
    """한글 지원 폰트를 최우선으로 찾아 로드합니다."""
    # 1) 프로젝트 로컬 폰트 파일 우선
    local_candidates = [
        'NotoSansKR-Regular.ttf', 'NotoSansKR-Medium.ttf',
        'NanumGothic.ttf', 'NanumGothicBold.ttf',
        'malgun.ttf', 'malgunbd.ttf', 'MalgunGothic.ttf',
        'AppleGothic.ttf', 'arialuni.ttf'
    ]
    for fname in local_candidates:
        if os.path.exists(fname):
            try:
                return pygame.font.Font(fname, size)
            except Exception:
                pass

    # 2) 시스템 폰트 매칭
    system_candidates = [
        'malgungothic', 'NanumGothic', 'NotoSansKR', 'Noto Sans CJK KR',
        'AppleGothic', 'Arial Unicode MS'
    ]
    try:
        matched = pygame.font.match_font(system_candidates)
        if matched:
            return pygame.font.Font(matched, size)
    except Exception:
        pass

    # 3) 최후 수단: 기본 폰트 (한글 미표시 가능)
    return pygame.font.Font(None, size)

score_font = load_korean_font(22)
message_font = load_korean_font(32)
footer_font = load_korean_font(18)

# --- [!!!] 1-A. 스프라이트 시트 로드 헬퍼 함수 [!!!] ---
def load_sprite_sheet(filename, frame_count):
    """
    가로로 긴 스프라이트 시트를 불러와 frame_count 만큼 잘라서 
    Surface 리스트로 반환합니다.
    """
    frames = []
    try:
        sheet = pygame.image.load(filename).convert_alpha()
        sheet_width, sheet_height = sheet.get_size()
        frame_width = sheet_width // frame_count
        frame_height = sheet_height
        
        for i in range(frame_count):
            # (i * frame_width, 0) 위치에서 (frame_width, frame_height) 크기만큼
            # 사각형 영역(rect)을 정의합니다.
            rect = pygame.Rect(i * frame_width, 0, frame_width, frame_height)
            
            # 투명 배경을 지원하는(SRCALPHA) 새 Surface를 만듭니다.
            frame = pygame.Surface((frame_width, frame_height), pygame.SRCALPHA)
            
            # 위에서 정의한 rect 영역만 잘라서(blit) 새 frame에 붙여넣습니다.
            frame.blit(sheet, (0, 0), rect)
            frames.append(frame)
        
        return frames, True
    except FileNotFoundError:
        print(f"경고: 스프라이트 시트 '{filename}'을(를) 찾을 수 없습니다.")
        return [], False
    except Exception as e:
        print(f"스프라이트 시트 로드 중 오류 발생: {e}")
        return [], False

# --- 1-A-2. 투명 여백 제거 유틸 ---
def trim_transparent_border(surface, bottom_padding=0):
    """
    Surface의 알파(투명) 테두리를 제거해 실제 픽셀 외곽만 남깁니다.
    bottom_padding으로 바닥 여백을 조금 추가할 수 있습니다.
    """
    # pygame 2.x: Surface.get_bounding_rect(min_alpha=1) 사용
    bbox = surface.get_bounding_rect(1)
    if bbox.width == 0 or bbox.height == 0:
        return surface
    trimmed = pygame.Surface((bbox.width, bbox.height + bottom_padding), pygame.SRCALPHA)
    trimmed.blit(surface, (-bbox.x, -bbox.y))
    return trimmed

# --- 1-A-3. 가로 스프라이트 시트 자동 분할 로더 ---
def load_sprite_sheet_auto(filename):
    """
    이미지 폭/높이를 이용해 가로 프레임 수를 자동 추정하여 분할합니다.
    - 일반적으로 시트의 높이 == 프레임 높이, 폭 = 높이 * 프레임수
    - 위 조건이 아니면 단일 프레임으로 처리합니다.
    """
    try:
        sheet = pygame.image.load(filename).convert_alpha()
        sheet_width, sheet_height = sheet.get_size()

        if sheet_width >= sheet_height * 2 and sheet_width % sheet_height == 0:
            frame_count = sheet_width // sheet_height
        else:
            frame_count = 1

        frames = []
        frame_width = sheet_width // frame_count
        frame_height = sheet_height
        for i in range(frame_count):
            rect = pygame.Rect(i * frame_width, 0, frame_width, frame_height)
            frame = pygame.Surface((frame_width, frame_height), pygame.SRCALPHA)
            frame.blit(sheet, (0, 0), rect)
            frames.append(frame)
        return frames, True
    except FileNotFoundError:
        print(f"경고: 이미지 파일 '{filename}'을(를) 찾을 수 없습니다.")
        return [], False
    except Exception as e:
        print(f"자동 스프라이트 시트 로드 중 오류: {e}")
        return [], False

# --- [!!!] 1-B. 이미지 로드 [!!!] ---
# 달리기: run.png (자동 분할)
run_images, IMAGES_LOADED = load_sprite_sheet_auto(asset_path("run.png"))

if IMAGES_LOADED:
    # 게임에 어울리도록 높이 기준으로 스케일링(비율 유지) 후 투명 여백 제거
    TARGET_HEIGHT = 80
    processed_frames = []
    for frame in run_images:
        w, h = frame.get_size()
        new_w = max(1, int(w * (TARGET_HEIGHT / h)))
        scaled = pygame.transform.smoothscale(frame, (new_w, TARGET_HEIGHT))
        trimmed = trim_transparent_border(scaled, bottom_padding=2)
        processed_frames.append(trimmed)
    run_images = processed_frames

    # 점프 이미지는 동일 프레임 사용
    jump_image = run_images[0]
else:
    print("경고: 이미지 파일을 찾을 수 없습니다. 기본 사각형으로 대체합니다.")
    run_images = []
    jump_image = None
    # (이미지 로드 실패 시, Player 클래스가 알아서 사각형으로 대체합니다)

# --- 1-B-2. 장애물 이미지 로드 (st.png) ---
try:
    obs_raw = pygame.image.load(asset_path("st.png")).convert_alpha()
    TARGET_OBS_HEIGHT = 60
    ow, oh = obs_raw.get_size()
    new_ow = max(1, int(ow * (TARGET_OBS_HEIGHT / oh)))
    obs_scaled = pygame.transform.smoothscale(obs_raw, (new_ow, TARGET_OBS_HEIGHT))
    OBSTACLE_IMAGE = trim_transparent_border(obs_scaled)
except Exception as e:
    print(f"장애물 이미지 로드 실패: {e}")
    OBSTACLE_IMAGE = None

# --- 1-B-3. 날아다니는 장애물 이미지 로드 (fly.png) ---
try:
    fly_raw = pygame.image.load(asset_path("fly.png")).convert_alpha()
    TARGET_FLY_HEIGHT = 55
    fw, fh = fly_raw.get_size()
    new_fw = max(1, int(fw * (TARGET_FLY_HEIGHT / fh)))
    fly_scaled = pygame.transform.smoothscale(fly_raw, (new_fw, TARGET_FLY_HEIGHT))
    FLY_IMAGE = trim_transparent_border(fly_scaled)
except Exception as e:
    print(f"비행 장애물 이미지 로드 실패: {e}")
    FLY_IMAGE = None

# --- 1-B-4. 철제 장애물 이미지 로드 (iron.png) ---
try:
    iron_raw = pygame.image.load(asset_path("iron.png")).convert_alpha()
    TARGET_IRON_HEIGHT = 70
    iw, ih = iron_raw.get_size()
    new_iw = max(1, int(iw * (TARGET_IRON_HEIGHT / ih)))
    iron_scaled = pygame.transform.smoothscale(iron_raw, (new_iw, TARGET_IRON_HEIGHT))
    IRON_IMAGE = trim_transparent_border(iron_scaled)
except Exception as e:
    print(f"철제 장애물 이미지 로드 실패: {e}")
    IRON_IMAGE = None

# --- 1-B-5. 창 아이콘(로고) 설정 ---
try:
    logo_surface = pygame.image.load(asset_path("logo.png")).convert_alpha()
    ICON_SIZE = 64
    logo_icon = pygame.transform.smoothscale(logo_surface, (ICON_SIZE, ICON_SIZE))
    pygame.display.set_icon(logo_icon)
except Exception as e:
    print(f"창 아이콘 로드 실패: {e}")


# --- 2. 플레이어 클래스 (스프라이트 시트 버전) ---
class Player(pygame.sprite.Sprite):
    def __init__(self):
        super().__init__()
        
        self.is_image_based = IMAGES_LOADED
        self.anim_counter = 0 # 애니메이션 프레임 카운터
        self.image_index = 0  # 현재 표시할 달리기 이미지 인덱스
        self.moving_left = False
        self.moving_right = False
        self.last_shot_time = 0
        self.last_shield_time = -SHIELD_COOLDOWN_MS
        
        if self.is_image_based:
            # 1. 이미지 기반으로 초기화
            self.run_images = run_images
            self.jump_image = jump_image
            self.crouch_image = None
            
            # (선택) 쉴드 이미지를 따로 준비했다면 여기서 로드
            # self.shield_run_images = load_sprite_sheet("k_shield.png", 8)[0]
            # self.shield_jump_image = self.shield_run_images[0]
            
            self.image = self.run_images[self.image_index]
            self.rect = self.image.get_rect()
            self.mask = pygame.mask.from_surface(self.image)
        else:
            # 2. (fallback) 이미지 로드 실패 시 사각형으로 초기화
            self.original_image = pygame.Surface([40, 60])
            self.original_image.fill((255,0,0)) # RED
            self.shield_image = pygame.Surface([40, 60])
            self.shield_image.fill(PURPLE)
            self.image = self.original_image
            self.rect = self.image.get_rect()
            self.mask = pygame.mask.from_surface(self.image)

        self.rect.x = 50
        self.rect.bottom = GROUND_Y
        self.vel_y = 0
        self.is_jumping = False
        
        self.shielded = False
        self.shield_end_time = 0

    def _set_image_keep_bottom(self, new_image):
        """이미지 교체 시 바닥과 좌측 위치를 유지합니다."""
        if new_image is None:
            return
        old_left = self.rect.left
        old_bottom = self.rect.bottom
        self.image = new_image
        self.rect = self.image.get_rect()
        self.rect.left = old_left
        self.rect.bottom = old_bottom
        self.mask = pygame.mask.from_surface(self.image)

    def update(self):
        # 1. 좌우 이동 (종스크롤: 수평 이동만)
        dx = 0
        if self.moving_left:
            dx -= PLAYER_SPEED
        if self.moving_right:
            dx += PLAYER_SPEED
        self.rect.x += dx
        # 화면 경계 제한
        if self.rect.left < 0:
            self.rect.left = 0
        if self.rect.right > SCREEN_WIDTH:
            self.rect.right = SCREEN_WIDTH
        # 플레이어는 바닥 라인에 붙어있도록 유지
        self.rect.bottom = GROUND_Y

        # 2. 쉴드 상태 확인
        current_time = pygame.time.get_ticks()
        if self.shielded and current_time > self.shield_end_time:
            self.shielded = False

        # 3. [!!!] 애니메이션 및 이미지 업데이트 [!!!]
        if self.is_image_based:
            
            # (선택) 쉴드 상태에 따라 사용할 이미지 리스트 결정
            # if self.shielded and hasattr(self, 'shield_run_images'):
            #     current_run_list = self.shield_run_images
            #     current_jump_image = self.shield_jump_image
            # else:
            #     current_run_list = self.run_images
            #     current_jump_image = self.jump_image
            
            # (간단 버전) 쉴드 시에도 이미지는 동일하게 사용
            current_run_list = self.run_images
            current_jump_image = self.jump_image

            desired_image = None
            if self.is_jumping:
                desired_image = current_jump_image
            else:
                # 땅에 있을 때 (달리기 애니메이션)
                self.anim_counter = (self.anim_counter + 1) % 5
                if self.anim_counter == 0:
                    self.image_index = (self.image_index + 1) % len(current_run_list)
                desired_image = current_run_list[self.image_index]

            if desired_image is not None and desired_image != self.image:
                self._set_image_keep_bottom(desired_image)
        
        else:
            # (fallback) 사각형 색상 변경
            if self.shielded:
                self.image = self.shield_image
            else:
                self.image = self.original_image

        # 이미지가 바뀔 때만(_set_image_keep_bottom) 마스크를 갱신합니다. (최적화)

    def jump(self):
        # 종스크롤 모드: 점프 미사용
        return
            
    def cut_jump(self):
        return

    def activate_shield(self):
        self.shielded = True
        self.shield_end_time = pygame.time.get_ticks() + SHIELD_DURATION
        if not self.is_image_based:
            self.image = self.shield_image

    def shoot(self, bullets_group, all_sprites_group):
        now = pygame.time.get_ticks()
        if now - self.last_shot_time < SHOOT_COOLDOWN_MS:
            return
        self.last_shot_time = now
        bx = self.rect.centerx
        by = self.rect.top - 6
        bullet = Bullet(bx, by)
        bullets_group.add(bullet)
        all_sprites_group.add(bullet)

    def try_activate_shield(self):
        now = pygame.time.get_ticks()
        if self.shielded:
            return
        if now - self.last_shield_time < SHIELD_COOLDOWN_MS:
            return
        self.last_shield_time = now
        self.activate_shield()

# --- 3. 장애물 클래스 ---
# (v4와 동일)
class Obstacle(pygame.sprite.Sprite):
    def __init__(self, type='ground'):
        super().__init__()
        self.type = type
        if self.type == 'ground':
            if 'OBSTACLE_IMAGE' in globals() and OBSTACLE_IMAGE is not None:
                self.image = OBSTACLE_IMAGE.copy()
                self.rect = self.image.get_rect()
                self.rect.top = -self.rect.height
                self.rect.x = random.randrange(0, max(1, SCREEN_WIDTH - self.rect.width))
            else:
                width = random.randrange(20, 40)
                height = random.randrange(30, 70)
                self.image = pygame.Surface([width, height])
                self.image.fill(GREEN)
                self.rect = self.image.get_rect()
                self.rect.top = -self.rect.height
                self.rect.x = random.randrange(0, max(1, SCREEN_WIDTH - self.rect.width))
        elif self.type == 'flying':
            if 'FLY_IMAGE' in globals() and FLY_IMAGE is not None:
                self.image = FLY_IMAGE.copy()
                self.rect = self.image.get_rect()
                # 화면 상단에서 스폰
                self.rect.top = -self.rect.height
                self.rect.x = random.randrange(0, max(1, SCREEN_WIDTH - self.rect.width))
            else:
                width = random.randrange(30, 50)
                height = random.randrange(20, 40)
                self.image = pygame.Surface([width, height])
                self.image.fill(BLUE)
                self.rect = self.image.get_rect()
                self.rect.top = -self.rect.height
                self.rect.x = random.randrange(0, max(1, SCREEN_WIDTH - self.rect.width)) 
        elif self.type == 'iron':
            if 'IRON_IMAGE' in globals() and IRON_IMAGE is not None:
                self.image = IRON_IMAGE.copy()
                self.rect = self.image.get_rect()
                self.rect.top = -self.rect.height
                self.rect.x = random.randrange(0, max(1, SCREEN_WIDTH - self.rect.width))
            else:
                width = random.randrange(40, 80)
                height = random.randrange(20, 40)
                self.image = pygame.Surface([width, height])
                self.image.fill((90, 90, 90))
                self.rect = self.image.get_rect()
                self.rect.top = -self.rect.height
                self.rect.x = random.randrange(0, max(1, SCREEN_WIDTH - self.rect.width))
        # 픽셀 충돌용 마스크
        self.mask = pygame.mask.from_surface(self.image)
        # 수직 스크롤이므로 초기 x는 위에서 설정됨

    def update(self, game_speed):
        self.rect.y += game_speed
        if self.rect.top > SCREEN_HEIGHT:
            self.kill()

# --- 4. 아이템 클래스 ---
# (v4와 동일)
class Item(pygame.sprite.Sprite):
    def __init__(self):
        super().__init__()
        self.image = pygame.Surface([20, 20])
        self.image.fill(GOLD) 
        self.rect = self.image.get_rect()
        self.rect.x = random.randrange(0, max(1, SCREEN_WIDTH - self.rect.width))
        self.rect.y = -random.randrange(40, 160)
        # 픽셀 충돌용 마스크
        self.mask = pygame.mask.from_surface(self.image)

    def update(self, game_speed):
        self.rect.y += game_speed
        if self.rect.top > SCREEN_HEIGHT:
            self.kill()


# --- 4-B. 총알 클래스 ---
class Bullet(pygame.sprite.Sprite):
    def __init__(self, x, y):
        super().__init__()
        self.image = pygame.Surface([6, 14], pygame.SRCALPHA)
        self.image.fill((20, 20, 20))
        self.rect = self.image.get_rect()
        self.rect.centerx = x
        self.rect.bottom = y
        self.mask = pygame.mask.from_surface(self.image)

    def update(self, _):
        self.rect.y -= BULLET_SPEED
        if self.rect.bottom < 0:
            self.kill()

# --- 5. 텍스트 그리기 헬퍼 ---
# (v4와 동일)
def draw_text(text, font, color, surface, x, y, center=True):
    text_obj = font.render(text, True, color)
    text_rect = text_obj.get_rect()
    if center:
        text_rect.center = (x, y)
    else:
        text_rect.topleft = (x, y)
    surface.blit(text_obj, text_rect)

# --- 6. 메인 게임 루프 ---
# (v4와 동일, 겹침 방지 로직 포함)
def game_loop():
    game_state = 'PLAYING'
    all_sprites = pygame.sprite.Group()
    obstacles = pygame.sprite.Group()
    items = pygame.sprite.Group() 
    bullets = pygame.sprite.Group()
    
    player = Player()
    all_sprites.add(player)
    
    score = 0
    game_speed = BASE_GAME_SPEED
    
    last_obstacle_spawn_time = 0
    obstacle_spawn_delay = 800 
    last_item_spawn_time = 0
    item_spawn_delay = random.randrange(8000, 15000) 
    countdown_end_time = None  # ESC 재개 카운트다운 종료 시간

    running = True
    while running:
        current_time = pygame.time.get_ticks()
        
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                pygame.quit()
                sys.exit()
            
            if event.type == pygame.KEYDOWN:
                if game_state == 'PLAYING':
                    if event.key == pygame.K_LEFT or event.key == pygame.K_a:
                        player.moving_left = True
                    if event.key == pygame.K_RIGHT or event.key == pygame.K_d:
                        player.moving_right = True
                    if event.key == pygame.K_SPACE or event.key == pygame.K_UP:
                        player.shoot(bullets, all_sprites)
                    if event.key == pygame.K_LCTRL or event.key == pygame.K_RCTRL:
                        player.try_activate_shield()
                    if event.key == pygame.K_ESCAPE:
                        game_state = 'PAUSED'
                elif game_state == 'GAME_OVER':
                    if event.key == pygame.K_r:
                        game_loop()
                        return
                    if event.key == pygame.K_e:
                        pygame.quit()
                        sys.exit()
                elif game_state == 'PAUSED':
                    if event.key == pygame.K_ESCAPE:
                        countdown_end_time = pygame.time.get_ticks() + 3000
                        game_state = 'COUNTDOWN'
                        
            if event.type == pygame.KEYUP:
                if game_state == 'PLAYING':
                    if event.key == pygame.K_LEFT or event.key == pygame.K_a:
                        player.moving_left = False
                    if event.key == pygame.K_RIGHT or event.key == pygame.K_d:
                        player.moving_right = False

        if game_state == 'PLAYING':
            player.update()
            obstacles.update(game_speed)
            items.update(game_speed)
            bullets.update(game_speed)
            
            # 장애물 생성
            if current_time - last_obstacle_spawn_time > obstacle_spawn_delay:
                last_obstacle_spawn_time = current_time 
                
                # 확률로 타입 선택 (flying 20%, iron 15%, 나머지 ground)
                r = random.random()
                if r < 0.20:
                    new_obstacle = Obstacle(type='flying')
                elif r < 0.35:
                    new_obstacle = Obstacle(type='iron')
                else:
                    new_obstacle = Obstacle(type='ground')
                all_sprites.add(new_obstacle)
                obstacles.add(new_obstacle)
                
                # 더 자주 스폰되도록 간격 축소 (점수 오를수록 더 촘촘)
                min_delay = max(150, 900 - score // 10)
                max_delay = max(350, 1500 - score // 10)
                obstacle_spawn_delay = random.randrange(min_delay, max_delay)

                # 추가 스폰(확률 30%)로 동시 낙하 강화
                if random.random() < 0.30:
                    r2 = random.random()
                    if r2 < 0.20:
                        extra_obstacle = Obstacle(type='flying')
                    elif r2 < 0.35:
                        extra_obstacle = Obstacle(type='iron')
                    else:
                        extra_obstacle = Obstacle(type='ground')
                    all_sprites.add(extra_obstacle)
                    obstacles.add(extra_obstacle)

            # 아이템 생성 (겹침 방지)
            if current_time - last_item_spawn_time > item_spawn_delay:
                if current_time - last_obstacle_spawn_time < 1500:
                    last_item_spawn_time = current_time 
                else:
                    last_item_spawn_time = current_time
                    new_item = Item()
                    all_sprites.add(new_item)
                    items.add(new_item)
                    item_spawn_delay = random.randrange(10000, 20000) 

            # 충돌: 아이템 (픽셀 단위)
            item_hits = pygame.sprite.spritecollide(player, items, True, pygame.sprite.collide_mask) 
            for item in item_hits:
                player.activate_shield()

            # 충돌: 장애물 (픽셀 단위)
            obstacle_hits = pygame.sprite.spritecollide(player, obstacles, False, pygame.sprite.collide_mask)
            if obstacle_hits:
                if player.shielded:
                    obstacle_hits[0].kill() 
                    player.shielded = False 
                    # (이미지 기반일 경우 update()가 이미지 복구)
                else:
                    game_state = 'GAME_OVER'

            # 충돌: 총알 ↔ 장애물 (픽셀 단위) + 유형별 점수 가산
            bullet_hits = pygame.sprite.groupcollide(bullets, obstacles, True, True, pygame.sprite.collide_mask)
            if bullet_hits:
                for obs_list in bullet_hits.values():
                    for obs in obs_list:
                        if getattr(obs, 'type', '') == 'iron':
                            score += 20  # 화면 표시 기준 +2
                        elif getattr(obs, 'type', '') == 'flying':
                            score += 30  # 화면 표시 기준 +3
                        else:
                            score += 10  # 화면 표시 기준 +1

            # 점수 및 속도
            score += 1
            if score % 100 == 0 and game_speed < 15:
                game_speed += 0.5 

        # --- 그리기 ---
        screen.fill(WHITE)
        all_sprites.draw(screen)
        draw_text(f"Score: {score // 10}", score_font, BLACK, screen, 10, 10, center=False)
        
        if player.shielded:
            remaining_time = (player.shield_end_time - current_time) // 1000 + 1
            # (쉴드 이미지가 따로 없다면, 타이머만 표시)
            draw_text(f"Shield: {remaining_time}", score_font, PURPLE, screen, SCREEN_WIDTH - 150, 10, center=False)
        else:
            # 쉴드 쿨다운 표시
            cd_left_ms = (player.last_shield_time + SHIELD_COOLDOWN_MS) - current_time
            if cd_left_ms > 0:
                cd_left = (cd_left_ms + 999) // 1000
                draw_text(f"Shield CD: {cd_left}", score_font, BLACK, screen, SCREEN_WIDTH - 180, 40, center=False)

        if game_state == 'GAME_OVER':
            draw_text("GAME OVER", message_font, BLACK, screen, SCREEN_WIDTH // 2, SCREEN_HEIGHT // 3, center=True)
            draw_text("R 키: 재시작", score_font, BLACK, screen, SCREEN_WIDTH // 2, SCREEN_HEIGHT // 2 - 15, center=True)
            draw_text("E 키: 종료", score_font, BLACK, screen, SCREEN_WIDTH // 2, SCREEN_HEIGHT // 2 + 15, center=True)
        elif game_state == 'PAUSED':
            draw_text("PAUSED", message_font, BLACK, screen, SCREEN_WIDTH // 2, SCREEN_HEIGHT // 3, center=True)
            draw_text("Press ESC to Resume (3s)", score_font, BLACK, screen, SCREEN_WIDTH // 2, SCREEN_HEIGHT // 2, center=True)
        elif game_state == 'COUNTDOWN':
            # 카운트다운 숫자 표시, 0이 되면 다시 PLAYING
            if countdown_end_time is not None:
                ms_left = countdown_end_time - current_time
                if ms_left <= 0:
                    game_state = 'PLAYING'
                else:
                    sec_left = (ms_left + 999) // 1000  # 3,2,1
                    draw_text(str(sec_left), message_font, BLACK, screen, SCREEN_WIDTH // 2, SCREEN_HEIGHT // 2, center=True)

        # --- Footer (항상 화면 하단에 표시) ---
        footer_rect = pygame.Rect(0, SCREEN_HEIGHT - FOOTER_HEIGHT, SCREEN_WIDTH, FOOTER_HEIGHT)
        pygame.draw.rect(screen, FOOTER_BG, footer_rect)
        footer_text = "←/→ 이동  •  스페이스 발사  •  Ctrl 쉴드  •  ESC 일시정지"
        draw_text(footer_text, footer_font, BLACK, screen, SCREEN_WIDTH // 2, SCREEN_HEIGHT - FOOTER_HEIGHT // 2, center=True)

        pygame.display.flip()
        clock.tick(FPS)

# --- 7. 게임 시작 ---
if __name__ == "__main__":
    game_loop()
    pygame.quit()