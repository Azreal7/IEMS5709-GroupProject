# Final Group Project Abstract

Group 5

## Project Topic

**LLM Chinese Chess Endgame Training System: A Web-Based Human-vs-AI Xiangqi Platform with Rule Validation, Retrieval-Augmented Coaching, Preset Endgames, and Explainable AI Moves**

## Abstract

This project aims to design and implement a web-based Chinese Chess (Xiangqi) endgame training system in which a human player controls the red side and competes against an AI-controlled black side. The system combines a React frontend, a Django backend, a rule-based Xiangqi engine, preset endgame configurations, a local retrieval-augmented generation (RAG) knowledge base, and a large language model (LLM) decision module. In addition to a standard opening board, the system provides multiple preset endgame scenarios with different difficulty levels so that users can practice typical Xiangqi winning techniques. The backend is responsible for validating moves, maintaining game state, generating legal moves, recording move history, supporting undo operations, and retrieving relevant Xiangqi knowledge for both move explanation and position coaching. The LLM module selects a legal move from the backend-generated candidates and returns a short explanation for its decision, while a dedicated coaching interface can generate teaching-style guidance for the current position. To ensure robustness, the system also includes a deterministic fallback strategy when the LLM service is unavailable, and a local retrieval fallback when embeddings are unavailable. Through this project, we demonstrate how traditional game logic, structured software modules, retrieval, and modern AI services can be integrated into a complete interactive training platform.

## Objectives of the Project

### Overarching Objective

To build a reliable and interactive single-player Xiangqi platform for both normal play and endgame training, integrating traditional rule-based game logic with retrieval-augmented LLM-based move selection, explanation, and coaching.

### Demonstrable Goals

1. Implement a playable Chinese Chess web application with a graphical board interface.
2. Enforce valid Xiangqi movement rules for all piece types through a backend rule engine.
3. Support complete game state management, including game creation, move execution, history tracking, and undo operations.
4. Provide multiple preset endgame scenarios with descriptions and difficulty levels for guided practice.
5. Integrate an LLM to select AI moves only from backend-generated legal move candidates.
6. Provide retrieval-enhanced, human-readable explanations for AI decisions to improve transparency.
7. Offer a coaching function that explains the current position with Xiangqi technique references.
8. Ensure the system remains usable when the external AI service is unavailable by using a deterministic fallback strategy.
9. Demonstrate frontend-backend communication through RESTful API endpoints.
10. Verify core game logic, retrieval behavior, and preset legality through backend test cases.

## Software Architecture and Operation of the System

### Block Diagram

```mermaid
flowchart LR
    A[Human Player] --> B[React Frontend]
    B -->|GET /api/presets| C[Django Backend]
    B -->|POST/GET Game APIs| C
    C --> D[Game Views / API Layer]
    D --> E0[Preset Manager]
    D --> E[Xiangqi Rule Engine]
    D --> F[RAG Retrieval Layer]
    D --> G[LLM Move Selector / Coach]
    F --> H[Local Knowledge Base]
    G -->|Call OpenAI API| I[LLM Service]
    D --> J[GameSession Database]
    E0 --> D
    E --> D
    F --> D
    G --> D
    H --> F
    J --> D
    D --> B
    B --> A
```

### System Operation

1. When the page loads, the frontend first requests the list of available presets from the backend.
2. The player chooses either the standard opening or one preset endgame scenario.
3. The frontend sends a request to create a new game session with the selected preset.
4. The backend initializes the board, current turn, game status, and move history based on the preset definition.
5. When the player selects a move, the frontend sends the source and destination coordinates to the backend.
6. The rule engine validates the move according to Xiangqi rules and updates the board if the move is legal.
7. The backend then computes all legal moves for the AI side.
8. The backend retrieves relevant Xiangqi knowledge from the local RAG index based on the board state, legal moves, and recent history.
9. The LLM module chooses one move from the legal move list and returns a short reason grounded in both the current position and the retrieved knowledge.
10. If the LLM fails or is unavailable, the system selects a fallback legal move; if embeddings fail, retrieval falls back to a local hash-based strategy.
11. The backend saves the updated state and returns the new board, history, explanation, and knowledge references to the frontend.
12. The frontend refreshes the board, displays the AI move result, and can request a coaching explanation for the current position until the game ends or the user requests an undo.

### UML Sequence Diagram

```mermaid
sequenceDiagram
    actor User
    participant Frontend as React Frontend
    participant API as Django API
    participant Preset as Preset Manager
    participant Engine as Rule Engine
    participant RAG as RAG Retrieval Layer
    participant LLM as LLM Selector / Coach
    participant DB as GameSession DB
    participant KB as Local Knowledge Base
    participant OpenAI as OpenAI API

    User->>Frontend: Open application
    Frontend->>API: GET /api/presets/
    API->>Preset: list_presets()
    Preset-->>API: Preset metadata
    API-->>Frontend: Preset list

    User->>Frontend: Select preset and start game
    Frontend->>API: POST /api/games/ {preset}
    API->>Preset: create_game_state(preset)
    Preset-->>API: Initial board state
    API->>DB: Create GameSession
    DB-->>API: New game state
    API-->>Frontend: Game JSON
    Frontend-->>User: Render board

    User->>Frontend: Select and submit move
    Frontend->>API: POST /api/games/{id}/moves/
    API->>Engine: apply_checked_move(...)
    Engine-->>API: Validated updated board
    API->>DB: Save player move
    DB-->>API: Saved
    API-->>Frontend: Updated game state

    Frontend->>API: POST /api/games/{id}/ai-move/
    API->>Engine: legal_moves(board, black)
    Engine-->>API: Legal move list
    API->>RAG: retrieve(board, legal_moves, history)
    RAG->>KB: Search local knowledge index
    KB-->>RAG: Relevant Xiangqi knowledge chunks
    RAG-->>API: Retrieved context
    API->>LLM: choose_ai_move(board, legal_moves)
    LLM->>OpenAI: Request move selection
    OpenAI-->>LLM: move_id + reason
    LLM-->>API: Selected legal move
    API->>Engine: apply_move(...)
    API->>DB: Save AI move
    DB-->>API: Saved
    API-->>Frontend: Updated game state + reason + references
    Frontend-->>User: Show AI move and explanation

    User->>Frontend: Request coaching explanation
    Frontend->>API: POST /api/games/{id}/coach/
    API->>RAG: retrieve(board, legal_moves, history)
    RAG->>KB: Search local knowledge index
    KB-->>RAG: Relevant technique references
    API->>LLM: coach_position(...)
    LLM->>OpenAI: Request position explanation
    OpenAI-->>LLM: summary + tips
    LLM-->>API: Coaching response
    API-->>Frontend: summary + tips + references
    Frontend-->>User: Show current-position coaching
```

## Software Modules Used in the System

### 1. Frontend Module

- Built with React and TypeScript.
- Displays the Xiangqi board, pieces, turn status, selected preset information, move history, and coaching panel.
- Allows the player to choose an endgame preset, start a new game, make moves, and undo moves.
- Sends API requests to the backend, requests coaching explanations, and updates the interface dynamically.

### 2. Backend API Module

- Built with Django.
- Provides REST-style endpoints for listing presets, creating a game, retrieving a game, making a player move, triggering an AI move, requesting coaching explanations, and undoing a round.
- Coordinates data flow between the frontend, rule engine, retrieval layer, AI module, and database.

### 3. Preset and Scenario Module

- Stores predefined game scenarios, including the standard opening and several Xiangqi endgame training positions.
- Associates each preset with metadata such as name, difficulty, and description.
- Initializes legal starting states for guided practice and demonstration.

### 4. Xiangqi Rule Engine Module

- Encodes the legal movement rules for king, advisor, elephant, horse, rook, cannon, and soldier.
- Validates whether a move is legal.
- Detects tactical properties such as captures, check, recapture risk, and trade value.
- Determines game status such as ongoing game or winner.

### 5. Retrieval Module

- Stores Xiangqi knowledge files in the project and builds a local index through a Django management command.
- Retrieves technique-related text chunks based on the board state, candidate moves, and recent history.
- Supports local fallback retrieval when external embeddings are unavailable.

### 6. LLM Decision and Coaching Module

- Receives the board state and legal move list from the backend.
- Uses retrieved Xiangqi knowledge as auxiliary context.
- Selects one move only from valid candidates.
- Returns a short explanation for why the move is chosen.
- Generates teaching-style summaries and tips for the current position.
- Falls back to a deterministic local strategy if the LLM is unavailable or returns an invalid result.

### 7. Data Persistence Module

- Uses the `GameSession` model to store board state, current turn, game status, winner, and move history.
- Supports reconstruction of the game state for undo functionality.

### 8. Testing Module

- Includes backend test cases for move legality, piece behavior, tactical evaluation, retrieval fallback logic, coaching responses, and preset validity.
- Helps verify correctness and reduce the risk of rule errors.

## Demonstration Scenarios

### Scenario 1: Select a Preset Endgame

- The user opens the web application.
- The frontend loads the list of available presets from the backend.
- The user selects one endgame scenario with a visible difficulty level and description.

### Scenario 2: Start a New Game from the Selected Preset

- The user starts a game based on the selected preset.
- The backend initializes the corresponding board layout.
- The initial board is rendered and the player begins as the red side.

### Scenario 3: Human Player Makes a Legal Move

- The user selects a red piece and clicks a valid destination.
- The backend validates the move and updates the board.
- The new board state is shown immediately on the frontend.

### Scenario 4: AI Responds with a Legal Move

- After the player move, the AI side is triggered automatically.
- The backend generates all legal black-side moves.
- The backend retrieves relevant Xiangqi knowledge from the local RAG index.
- The LLM chooses one legal move and returns a short reason.
- The frontend displays the move, the explanation, and the referenced knowledge titles.

### Scenario 5: LLM Failure with Fallback Strategy

- If the OpenAI API key is missing or the LLM request fails, the backend activates a fallback move strategy.
- The AI still makes a valid move, ensuring the game remains playable.
- This demonstrates system robustness and graceful degradation.

### Scenario 6: Coaching the Current Position

- After one or more moves, the user requests a coaching explanation.
- The backend retrieves relevant Xiangqi knowledge for the current board state.
- The coaching module returns a summary, practical tips, and knowledge references.
- The frontend displays the coaching text in a dedicated side panel.

### Scenario 7: Undo the Last Round

- The user clicks the undo button.
- The backend removes the latest move pair (human move and AI move when available).
- The board and history are reconstructed and displayed again.

### Scenario 8: Endgame Victory Feedback

- When one king is captured or a side has no legal moves, the backend marks the game as ended.
- The frontend shows the winner clearly, and if the player wins, a result overlay is displayed.

## Expected Contribution and Value

This project demonstrates a practical software engineering case in which classical algorithmic logic, retrieval, and LLM-based intelligence are combined in one complete application. It shows how AI can be constrained by deterministic backend rules to produce safe, legal, and explainable decisions while still benefiting from domain knowledge stored in a local Xiangqi knowledge base. The preset endgame design and coaching interface further increase the educational value of the system by allowing focused practice on representative Xiangqi situations and immediate feedback on technique. The project also reflects key software engineering concepts, including modular design, API communication, state management, retrieval integration, fault tolerance, graceful degradation, and test-driven validation.
