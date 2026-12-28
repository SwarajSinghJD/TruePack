# Frontend asset inventory

| Item | Audit outcome |
| --- | --- |
| Former `adoption.webp`, `golden-retriever.webp`, and `veterinary.webp` | The files entered the repository in commit `593468a`. Git history, the project documentation and file metadata contained no usable source, author or license evidence. They were removed from the frontend source and production build. Their history is retained. |
| Current visual assets | React markup, in-repository CSS and Unicode symbols. The app uses installed system fonts and makes no font CDN request. The production frontend contains no bundled stock photography. |
| Provider photos and verification images | Submitted by users. The server validates and re-encodes approved formats, removes embedded metadata and protects private evidence downloads. Permission to publish a user’s photo must be confirmed during pilot onboarding and moderation. |
| Framework assets | Django Admin and Swagger assets ship with their pinned dependencies. Preserve their upstream notices when distributing the container images. [Django license](https://github.com/django/django/blob/stable/5.2.x/LICENSE) · [Swagger UI license](https://github.com/swagger-api/swagger-ui/blob/master/LICENSE) |

For future bundled assets, keep an inventory entry with the original URL or source, creator, license version, attribution text, permitted commercial uses and a copy of the receipt or permission where needed. Publish approved credits with the asset when its terms require it.
