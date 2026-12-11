# AI Model Setup

The release does not bundle YOLO weights or the RDD showcase image. The model card declares AGPL-3.0, and the project owner has not selected a project-wide license. The test image's specific redistribution rights have not been confirmed.

To enable inference:

1. Obtain a road-damage model that you are authorized to use and redistribute in your deployment.
2. Place the weights in a private local path or this directory; .pt and .onnx files are ignored by Git.
3. Set SRAMS_AI_MODEL_PATH in the root .env file to the model path.
4. Set SRAMS_AI_DAMAGE_ENABLED=true.
5. Run the AI tests with a sample image whose use you are authorized to test.

No dummy weights are supplied. Without a usable model, AI status is unavailable; other SRAMS features can run.

